#!/usr/bin/env python3
"""Fail-closed local/CI secret gate. Never print matched credential values."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
VERSION = '8.30.1'
ARCHIVES = {
    ('Darwin','arm64'): ('darwin_arm64','b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5'),
    ('Linux','x86_64'): ('linux_x64','551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb'),
}
TEMPLATES = {'.env.example','.env.sample','.env.template'}

def git(repo,*args):
    result=subprocess.run(['git','-C',str(repo),*args],capture_output=True)
    if result.returncode: raise RuntimeError('Git inspection failed; operation blocked.')
    return result.stdout

def forbidden(name):
    p=PurePosixPath(name);parts={part.lower() for part in p.parts};base=p.name.lower()
    if parts & {'secrets','.state','.tmp','.env','.ssh','.aws','.gnupg'}: return True
    if base in TEMPLATES: return False
    return (base.startswith('.env.') or base.endswith('.env') or
        bool(re.fullmatch(r'(?:(?:[a-z0-9_-]+_)?token(?:_[^.]+)?|(?:[a-z0-9_-]+_)?credentials(?:[^.]*)?|service[-_]account(?:[^.]*)?)\.json',base)) or
        base in {'slack-webhooks.json','id_rsa','id_ed25519','id_ecdsa','.netrc','.npmrc'} or
        base.endswith(('.pem','.key','.p12','.pfx','.keystore')))

def bootstrap():
    key=(platform.system(),platform.machine())
    if key not in ARCHIVES: raise RuntimeError('Unsupported scanner platform; operation blocked.')
    target=ROOT/'.state/security-tools'/('gitleaks-'+VERSION)
    # Executable fingerprint is retained separately after verifying the pinned archive.
    fingerprint=target.with_suffix('.sha256')
    if target.exists() and fingerprint.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest()!=fingerprint.read_text().strip():
            raise RuntimeError('Scanner executable changed; operation blocked. Reinstall from verified archive.')
        return target
    flavor,expected=ARCHIVES[key]
    url=f'https://github.com/gitleaks/gitleaks/releases/download/v{VERSION}/gitleaks_{VERSION}_{flavor}.tar.gz'
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.TemporaryDirectory(prefix='scanner-') as temp:
        archive=Path(temp)/'scanner.tar.gz'
        with urllib.request.urlopen(url,timeout=60) as response: archive.write_bytes(response.read())
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
            raise RuntimeError('Scanner archive checksum mismatch; operation blocked.')
        with tarfile.open(archive) as tar:
            member=tar.getmember('gitleaks')
            if not member.isfile(): raise RuntimeError('Invalid scanner archive.')
            binary=tar.extractfile(member).read()
    target.write_bytes(binary);target.chmod(0o700)
    fingerprint.write_text(hashlib.sha256(binary).hexdigest()+'\n');fingerprint.chmod(0o600)
    return target

def scan(repo,mode,push_input=''):
    scanner=bootstrap()
    names=git(repo,'ls-files','-z').decode().split('\0')
    if mode=='history':
        names+=git(repo,'log','--all','HEAD','--name-only','--pretty=format:').decode().splitlines()
    bad=sorted({n for n in names if n and forbidden(n)})
    if bad:
        print('BLOCKED: credential/private paths are tracked or present in history:')
        for name in bad: print('  '+name)
        return 1
    with tempfile.TemporaryDirectory(prefix='secret-guard-') as temp:
        temp=Path(temp)
        config=temp/'rules.toml';config.write_text('[extend]\nuseDefault = true\n')
        report=temp/'redacted.json'
        command=[str(scanner),'git',str(repo),'--config',str(config),
            '--redact=100','--no-banner','--no-color','--ignore-gitleaks-allow',
            '--gitleaks-ignore-path',str(temp/'no-exclusions'),
            '--report-format=json','--report-path',str(report),'--timeout=180']
        if mode=='staged': command+=['--pre-commit','--staged']
        else:
            revisions=[]
            for line in push_input.splitlines():
                fields=line.split()
                if len(fields)!=4: raise RuntimeError('Invalid pre-push input; operation blocked.')
                oid=fields[1]
                if not re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}',oid):
                    raise RuntimeError('Invalid push object ID; operation blocked.')
                if set(oid)!={'0'}: revisions.append(oid)
            git(repo,'rev-list','--all','HEAD',*revisions)
            command+=['--log-opts='+' '.join(['--all','HEAD',*revisions])]
        env=dict(os.environ)
        for name in ('GITLEAKS_CONFIG','GITLEAKS_CONFIG_TOML'): env.pop(name,None)
        result=subprocess.run(command,capture_output=True,env=env)
        if result.returncode not in (0,1): raise RuntimeError('Secret scanner did not complete; operation blocked.')
        # Gitleaks can return zero after an underlying git error; exit code alone is insufficient.
        if re.search(rb'(?i)(?:\bERR\b|\bfatal:|\bcommand aborted\b)',result.stderr):
            raise RuntimeError('Secret scanner reported an inspection error; operation blocked.')
        findings=json.loads(report.read_text()) if report.exists() else None
        if findings is None: raise RuntimeError('Missing scanner evidence; operation blocked.')
        if result.returncode or findings:
            print('BLOCKED: potential secrets found (values withheld):')
            for item in findings:
                print(f'  {item.get("File")}:{item.get("StartLine")} [{item.get("RuleID")}]')
            return 1
    print('Secret guard passed: forbidden paths absent; '+mode+' content scan clean.')
    return 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['install','staged','history'])
    parser.add_argument('--repo',type=Path,default=ROOT)
    parser.add_argument('--pre-push',action='store_true')
    args=parser.parse_args()
    try:
        if args.mode=='install':
            bootstrap()
            hooks=args.repo/'.githooks'
            for name in ('pre-commit','pre-push'): (hooks/name).chmod(0o755)
            git(args.repo,'config','--local','core.hooksPath',str(hooks.resolve()))
            print('Installed checksum-verified scanner and local pre-commit/pre-push hooks.')
            return 0
        return scan(args.repo,args.mode,sys.stdin.read() if args.pre_push else '')
    except Exception as exc:
        # Do not emit provider responses, source snippets, token-bearing URLs or tracebacks.
        print(str(exc) if isinstance(exc,RuntimeError) else 'Secret guard failed: '+type(exc).__name__+'; operation blocked.',file=sys.stderr)
        return 2

if __name__=='__main__': raise SystemExit(main())
