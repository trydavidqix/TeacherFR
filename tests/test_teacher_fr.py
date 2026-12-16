import json
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TeacherFRTest(unittest.TestCase):
    def test_agent_profile(self):
        path = ROOT / ".codex" / "agents" / "teacher_fr.toml"
        role = tomllib.loads(path.read_text(encoding="utf-8"))
        profile = json.loads((ROOT / "teacher_fr.json").read_text(encoding="utf-8"))
        self.assertEqual(role["name"], "teacher_fr")
        self.assertEqual(role["model"], "gpt-6.3-astra")
        self.assertEqual(role["model_reasoning_effort"], "high")
        self.assertTrue(role["description"].strip())
        self.assertIn("teacher_fr.json", role["developer_instructions"])
        self.assertEqual(profile["agent"], role["name"])
        self.assertEqual(profile["memory"], "romandie")
        self.assertEqual((profile["native"], profile["target"]), ("pt-BR", "fr-CH"))
        self.assertTrue(profile["scenarios"])
        for scene in profile["scenarios"]:
            for key in ("topic", "opening", "twist", "goal"):
                self.assertTrue(scene[key].strip())
