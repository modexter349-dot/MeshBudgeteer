import hashlib,json,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
from meshbudgeteer.core import inspect,optimize,MeshBudgeteerError
from meshbudgeteer.gltf import check_input,GltfError

def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
class SecurityTests(unittest.TestCase):
    def test_external_uri_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'input.gltf'
            for uri in ('https://example.org/a.bin','../a.bin','%2e%2e/a.bin','/etc/passwd'):
                p.write_text(json.dumps({'asset':{'version':'2.0'},'buffers':[{'uri':uri,'byteLength':1}]}))
                with self.assertRaises(GltfError): check_input(p)
    def test_skin_rejected_before_blender(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'skin.gltf';p.write_text(json.dumps({'asset':{'version':'2.0'},'skins':[{}]}))
            with self.assertRaises(GltfError):check_input(p,True)
    def test_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.glb';p.write_bytes(b'glTF')
            with self.assertRaises(GltfError):check_input(p)
    def test_existing_output_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.glb';p.write_bytes(b'hello');before=digest(p)
            with self.assertRaises(MeshBudgeteerError): optimize(p,p)
            self.assertEqual(digest(p),before)
@unittest.skipUnless(shutil.which('blender'),'Blender executable required')
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.folder=Path(cls.tmp.name)
        f=Path(__file__).with_name('make_fixture.py')
        subprocess.run(['blender','--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(f),'--',str(cls.folder)],check=True,capture_output=True,timeout=120)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_glb_and_blend(self):
        for ext in ('glb','blend','gltf'):
            with self.subTest(ext=ext):
                p=self.folder/f'sphere.{ext}';before=digest(p);info=inspect(p);self.assertGreater(info['triangles'],100)
                out=self.folder/f'optimized-{ext}.glb';r=optimize(p,out,mesh_ratio=.5,texture_size=64)
                self.assertEqual(digest(p),before);self.assertLess(r['after']['triangles'],r['before']['triangles']);self.assertGreater(r['after']['triangles'],0)
                self.assertEqual(r['after']['texture_count'],1);self.assertEqual((r['after']['textures'][0]['width'],r['after']['textures'][0]['height']),(64,32))
                self.assertEqual(r['after']['file_size_bytes'],out.stat().st_size)
                self.assertTrue(out.read_bytes().startswith(b'glTF'))
                with self.assertRaises(MeshBudgeteerError):optimize(p,out)
