import tempfile,unittest
from pathlib import Path
from tools import mathlib_research_container as m

class MathlibResearchContainerTests(unittest.TestCase):
    def test_library_paths_are_confined_to_read_only_mathlib(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"mathlib";root.mkdir()
            lib=root/".lake"/"build"/"lib"/"lean";lib.mkdir(parents=True)
            self.assertEqual(m.library_path(root,str(lib)),"/mathlib/.lake/build/lib/lean")
            absent=root/".lake"/"packages"/"Cli"/".lake"/"build"/"lib"/"lean"
            self.assertEqual(m.library_path(root,str(absent)+":"+str(lib)),"/mathlib/.lake/build/lib/lean")
            for value in ("", "relative/path",str(Path(tmp)),str(absent)):
                with self.assertRaises(ValueError):m.library_path(root,value)
            link=root/"escape";link.symlink_to(Path(tmp),target_is_directory=True)
            with self.assertRaises(ValueError):m.library_path(root,str(link))
            with self.assertRaises(ValueError):m.library_path(root,str(link/"absent")+":"+str(lib))

    def test_exact_core_library_mount_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"mathlib";root.mkdir()
            tc=Path(tmp)/"lean";core=tc/"lib/lean";core.mkdir(parents=True)
            lib=root/"lib";lib.mkdir()
            self.assertEqual(m.library_path(root,str(lib)+":"+str(core),tc),"/mathlib/lib:/lean/lib/lean")
            for wrong in (str(tc),str(core.parent),str(Path(tmp))):
                with self.assertRaises(ValueError):m.library_path(root,str(lib)+":"+wrong,tc)

    def test_mathlib_container_preserves_core_isolation(self):
        args=m.args_for(Path("/verified/mathlib"),"/mathlib/.lake/build/lib/lean","test",
            Path("/verified/lean"),Path("/proof.lean"),["/lean/bin/lean","/proof.lean"])
        for flag in ("--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges",
                     "--user=65534:65534","--pids-limit=64","--memory=3g","--memory-swap=3g","--cpus=1","--pull=never"):
            self.assertIn(flag,args)
        self.assertEqual(args.count("--mount"),3)
        self.assertIn("type=bind,source=/verified/mathlib,target=/mathlib,readonly",args)
        self.assertIn("LEAN_PATH=/mathlib/.lake/build/lib/lean",args)
        self.assertNotIn("--privileged",args)
