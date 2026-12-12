"""Adversarial secret-gate checks; generated test values never leave local temp repos."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import secret_guard as guard

class SecretGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard.bootstrap()

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='guard-tests-')
        self.repo=Path(self.temp.name)
        self.git('init','-q')
        self.git('config','user.email','test@example.invalid')
        self.git('config','user.name','Secret guard tests')
        self.git('config','commit.gpgsign','false')
        self.git('config','core.hooksPath',str(self.repo/'empty-hooks'))

    def tearDown(self):self.temp.cleanup()

    def git(self,*args):
        return subprocess.run(['git','-C',str(self.repo),*args],check=True,capture_output=True)

    def run_guard(self,mode):
        return subprocess.run([sys.executable,str(ROOT/'tools/secret_guard.py'),mode,'--repo',str(self.repo)],capture_output=True,text=True)

    def write(self,name,content):
        path=self.repo/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content)
        self.git('add','-f','--',name)

    def payload(self):
        value=hashlib.sha256(b'generated-local-security-test-value').hexdigest()
        return 'service_api_key = "'+value+'"\n',value

    def test_private_paths_block_but_templates_are_allowed(self):
        for name in ['.env','app/.env.local','app/private.env','secrets/a.json','.state/x','service-account.json','token_search_console.json','linkedin_token.json','private.pem']:
            self.assertTrue(guard.forbidden(name),name)
        for name in ['.env.example','app/.env.sample','app/.env.template','tools/example.py']:
            self.assertFalse(guard.forbidden(name),name)

    def test_forced_environment_file_still_blocks(self):
        self.write('.env','SETTING=nonsecret\n')
        result=self.run_guard('staged')
        self.assertEqual(result.returncode,1)
        self.assertIn('credential/private paths',result.stdout)

    def test_staged_secret_blocks_without_printing_value(self):
        payload,value=self.payload();self.write('config.py',payload)
        result=self.run_guard('staged')
        self.assertEqual(result.returncode,1)
        self.assertIn('potential secrets',result.stdout)
        self.assertNotIn(value,result.stdout+result.stderr)

    def test_clean_template_and_unstaged_content_do_not_change_index_scan(self):
        self.write('.env.example','SERVICE_API_KEY=REPLACE_ME\n')
        self.write('config.py','SETTING = "ordinary"\n')
        (self.repo/'config.py').write_text(self.payload()[0])
        result=self.run_guard('staged')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_secret_deleted_before_push_is_still_blocked(self):
        payload,value=self.payload();self.write('config.py',payload)
        self.git('commit','-qm','Synthetic introduction')
        self.git('rm','config.py');self.git('commit','-qm','Synthetic deletion')
        result=self.run_guard('history')
        self.assertEqual(result.returncode,1)
        self.assertIn('potential secrets',result.stdout)
        self.assertNotIn(value,result.stdout+result.stderr)

    def test_unavailable_scanner_fails_closed(self):
        with patch.object(guard,'bootstrap',side_effect=RuntimeError('Scanner unavailable')):
            with self.assertRaises(RuntimeError):guard.scan(self.repo,'staged')

    def test_zero_exit_with_scanner_error_is_not_an_all_clear(self):
        original=subprocess.run
        def fake(command,**kwargs):
            if command[0]=='git':return original(command,**kwargs)
            report=Path(command[command.index('--report-path')+1]);report.write_text('[]')
            return subprocess.CompletedProcess(command,0,b'',b'ERR underlying git inspection failed')
        with patch.object(guard.subprocess,'run',side_effect=fake):
            with self.assertRaisesRegex(RuntimeError,'inspection error'):guard.scan(self.repo,'staged')

    def install_hooks(self):
        for name in ['tools/secret_guard.py','.githooks/pre-commit','.githooks/pre-push']:
            target=self.repo/name;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,target)
            if name.startswith('.githooks/'):target.chmod(0o755)
        binary=guard.bootstrap();cache=self.repo/'.state/security-tools';cache.mkdir(parents=True)
        for source in [binary,binary.with_suffix('.sha256')]:
            target=cache/source.name;shutil.copyfile(source,target);target.chmod(source.stat().st_mode&0o777)
        self.git('config','core.hooksPath',str(self.repo/'.githooks'))

    def test_real_precommit_hook_rejects_secret(self):
        payload,value=self.payload();self.write('config.py',payload);self.install_hooks()
        result=subprocess.run(['git','-C',str(self.repo),'commit','-qm','Must be rejected'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('potential secrets',result.stdout+result.stderr)
        self.assertNotIn(value,result.stdout+result.stderr)
        head=subprocess.run(['git','-C',str(self.repo),'rev-parse','--verify','HEAD'],capture_output=True)
        self.assertNotEqual(head.returncode,0)

    def test_real_prepush_hook_stops_upload_of_deleted_secret(self):
        payload,value=self.payload();self.write('config.py',payload)
        self.git('commit','-qm','Synthetic introduction')
        self.git('rm','config.py');self.git('commit','-qm','Synthetic deletion')
        self.install_hooks()
        remote=self.repo/'receiver.git'
        subprocess.run(['git','init','--bare','-q',str(remote)],check=True,capture_output=True)
        result=subprocess.run(['git','-C',str(self.repo),'push',str(remote),'HEAD:refs/heads/main'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('potential secrets',result.stdout+result.stderr)
        self.assertNotIn(value,result.stdout+result.stderr)
        refs=subprocess.run(['git','--git-dir='+str(remote),'rev-list','--all','--count'],check=True,capture_output=True,text=True)
        self.assertEqual(refs.stdout.strip(),'0')

if __name__=='__main__':unittest.main()
