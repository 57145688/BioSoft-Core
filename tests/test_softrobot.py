"""Soft-robot SOFA scene contract tests; requires build123d and gmsh."""
import importlib.util,json,runpy,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from biosoft_softrobot import build_softrobot,hollow_box,_sorted_connectivity,cavity_topology,write_scene

HAS=all(importlib.util.find_spec(x) is not None for x in ("build123d","gmsh"))

class CavityTopologyTests(unittest.TestCase):
    def test_winding_and_rejections(self):
        nodes=[[0,0,0],[1,0,0],[0,1,0],[0,0,1]]
        tris=[[0,2,1],[0,1,3],[1,2,3],[2,0,3]]
        self.assertAlmostEqual(cavity_topology(nodes,tris)["signed_volume_mm3"],1/6)
        self.assertAlmostEqual(cavity_topology(nodes,[t[::-1] for t in tris])["signed_volume_mm3"],-1/6)
        for bad in (tris[:-1],tris+[tris[0]], [tris[0][::-1]]+tris[1:], [[0,0,1]]+tris[1:]):
            with self.assertRaises(ValueError):
                cavity_topology(nodes,bad)

    def test_rejects_shells_touching_at_only_one_vertex(self):
        nodes = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1],
                 [-1, 0, 0], [0, -1, 0], [0, 0, -1]]
        triangles = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3],
                     [0, 4, 5], [0, 6, 4], [0, 5, 6], [4, 6, 5]]
        with self.assertRaisesRegex(ValueError, "non-manifold cavity vertex"):
            cavity_topology(nodes, triangles)

    def test_rejects_pinched_vertex_on_edge_connected_surface(self):
        # The side walls join both caps, whose inward apex is the same vertex.
        nodes = [[0, 0, 0], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
                 [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1]]
        triangles = []
        for i in range(1, 5):
            j = i % 4 + 1
            triangles.extend(([0, i, j], [0, j + 4, i + 4],
                              [i, i + 4, j + 4], [i, j + 4, j]))
        with self.assertRaisesRegex(ValueError, "non-manifold cavity vertex"):
            cavity_topology(nodes, triangles)

    def test_rejects_disjoint_closed_shells(self):
        nodes = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
        faces = [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]]
        nodes += [[x + 3, y, z] for x, y, z in nodes]
        faces += [[i + 4 for i in face] for face in faces]
        with self.assertRaisesRegex(ValueError, "disconnected cavity surface"):
            cavity_topology(nodes, faces)

class SofaRunnerContractTests(unittest.TestCase):
    def test_generated_runner_and_engineering_pressure_contract(self):
        mesh = {
            "nodes_mm": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
            "tetrahedra": [[0, 1, 2, 3]],
            "cavity_triangles": [[0, 1, 2], [0, 3, 1], [1, 3, 2], [2, 3, 0]],
            "fixed_nodes": [0, 1, 2],
            "volume_mm3": 1 / 6,
            "cad_volume_mm3": 1 / 6,
            "minSICN": 1,
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            report = write_scene(mesh, out, pressure_kpa=20, dt_s=0.001)
            scene = json.loads((out / "scene.json").read_text(encoding="utf-8"))
            self.assertEqual(scene["cavity"]["pressure_kpa"], 20)
            self.assertEqual(scene["cavity"]["orientation"], "inward")
            self.assertEqual(scene["cavity"]["triangles"], mesh["cavity_triangles"])
            self.assertFalse(report["sofa_runtime_verified"])
            path = out / "run_sofa.py"
            runner = path.read_text(encoding="utf-8")
            compile(runner, str(path), "exec")
            self.assertIn("BlockGaussSeidelConstraintSolver", runner)
            self.assertIn("LinearSolverConstraintCorrection", runner)
            self.assertIn('cavity.findData("value")', runner)
            self.assertNotIn('pressure=S["cavity"]["pressure_kpa"]', runner)

            functions = runpy.run_path(str(path))
            mean_pressure = functions["mean_step_pressure_kpa"]
            self.assertEqual(mean_pressure(20, 0, 0, 0.001), 20)
            self.assertEqual(mean_pressure(0, 0.010, 0, 0.001), 0)
            self.assertAlmostEqual(mean_pressure(20, 0.004, 0, 0.001), 2.5)
            self.assertAlmostEqual(mean_pressure(20, 0.0015, 0.001, 0.001), 55 / 3)
            self.assertEqual(mean_pressure(20, 0.004, 0.004, 0.001), 20)
            for dt, steps in ((0.001, 10), (0.0005, 20)):
                impulse = sum(mean_pressure(20, 0.0037, i * dt, dt) * dt
                              for i in range(steps))
                self.assertAlmostEqual(impulse, 20 * (0.010 - 0.0037 / 2))

            main = functions["main"]
            for invalid in (-1, float("nan"), float("inf")):
                with self.assertRaisesRegex(ValueError, "finite and nonnegative"):
                    main(invalid)
            results = out / "results"
            results.mkdir()
            final = results / "final_positions.json"
            final.write_text("stale", encoding="utf-8")
            def failed_solve(evidence, pressure_ramp_s):
                self.assertEqual(pressure_ramp_s, 0.05)
                evidence["steps"].append({"step": 1, "inverted_or_collapsed_tetrahedra": 1})
                raise RuntimeError("negative Jacobian")
            with patch.dict(main.__globals__, solve=failed_solve):
                with self.assertRaisesRegex(RuntimeError, "negative Jacobian"):
                    main(0.05)
            self.assertFalse(final.exists())
            evidence = json.loads((results / "sofa_run.json").read_text(encoding="utf-8"))
            self.assertEqual(evidence["status"], "FAILED")
            self.assertEqual(evidence["steps"][0]["inverted_or_collapsed_tetrahedra"], 1)

@unittest.skipUnless(HAS,"build123d/gmsh not installed")
class SoftRobotTests(unittest.TestCase):
    def test_scene_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"scene"
            report=build_softrobot([40,20,10],[30,10,4],out,mesh_size_mm=3.0,pressure_kpa=20)
            self.assertEqual(report["status"],"SCENE_GENERATED")
            self.assertFalse(report["sofa_runtime_verified"])
            self.assertGreater(report["nodes"],0)
            self.assertGreater(report["tetrahedra"],0)
            self.assertGreater(report["cavity_triangles"],0)
            self.assertGreaterEqual(report["fixed_nodes"],3)
            self.assertAlmostEqual(report["volume_mm3"],6800,delta=6800*.05)
            scene=json.loads((out/"scene.json").read_text(encoding="utf-8"))
            nodes=len(scene["body"]["nodes_mm"])
            self.assertTrue(all(0<=n<nodes for tri in scene["cavity"]["triangles"] for n in tri))
            self.assertTrue(all(0<=n<nodes for n in scene["fixation"]["nodes"]))
            self.assertEqual(scene["cavity"]["pressure_kpa"],20)
            self.assertTrue(scene["cavity"]["closed"])
            self.assertAlmostEqual(abs(scene["cavity"]["signed_volume_mm3"]),1200,places=5)
            self.assertEqual(report["cavity_topology"]["orientation"],scene["cavity"]["orientation"])
            runner=(out/"run_sofa.py").read_text(encoding="utf-8")
            for name in ("SurfacePressureConstraint","TetrahedronFEMForceField","PartialFixedProjectiveConstraint"):
                self.assertIn(name,runner)
            for name in ("hollow_body.step","mesh.msh","mesh.json","scene.json","report.json"):
                self.assertTrue((out/name).is_file())
    def test_unsorted_node_tags(self):
        nodes,tets,tris=_sorted_connectivity(
            [40,10,70,20],[[0,0,1],[0,0,0],[1,0,0],[0,1,0]],
            [10,70,20,40],[10,20,70])
        self.assertEqual(nodes.tolist(),[[0,0,0],[0,1,0],[0,0,1],[1,0,0]])
        self.assertEqual(tets.tolist(),[[0,3,1,2]])
        self.assertEqual(tris.tolist(),[[0,1,3]])
        with self.assertRaises(ValueError):
            _sorted_connectivity([40,10,70,20],nodes,[10,70,20,99],[10,20,70])
    def test_wall_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                hollow_box([40,20,10],[39.02,10,4],tmp)
            body=hollow_box([40,20,10],[39,10,4],tmp)
            self.assertAlmostEqual(body["volume_mm3"],6440,places=5)
    def test_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):hollow_box([40,20,10],[40,10,4],tmp)
            with self.assertRaises(ValueError):hollow_box([40,20,10],[39.8,10,4],tmp)
            with self.assertRaises(ValueError):build_softrobot([40,20,10],[30,10,4],Path(tmp)/"bad",mesh_size_mm=.1)
            with self.assertRaises(ValueError):build_softrobot([40,20,10],[30,10,4],Path(tmp)/"bad2",pressure_kpa=-1)

if __name__=="__main__":unittest.main()
