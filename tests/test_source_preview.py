import unittest
from tools.build_source_preview import allowed
class SourcePreviewTests(unittest.TestCase):
    def test_source(self):
        for p in ("tools/studio.py","viewer/index.html","biosoft_materials.py","docs/USER_GUIDE.md"):self.assertTrue(allowed(p))
    def test_exclusion(self):
        for p in ("../private.json","/tmp/a.json","viewer/node_modules/pkg/a.js","examples/outputs/a.json",".venv/a.py",".git/config","HumanBio-Studio/a.py"):self.assertFalse(allowed(p))
