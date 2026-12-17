import unittest
from unittest.mock import patch
import prompt_quality as quality
import server


class PromptQualityTests(unittest.TestCase):
    def test_repetition_and_timing(self):
        concept = "Goku avança enquanto Saitama observa a cidade"
        shots = [{"action": concept, "start": 0, "end": 4},
                 {"action": concept, "start": 5, "end": 8}]
        warnings = quality.review({"concept": concept, "shots": shots})
        self.assertTrue(any("conceito" in w for w in warnings))
        self.assertTrue(any("anterior" in w for w in warnings))
        self.assertTrue(any("tempos" in w for w in warnings))

    def test_names_survive_translation(self):
        protected, restore = quality.protect_names(["Goku observa Saitama."], ["Goku", "Saitama"])
        self.assertNotIn("Goku", protected[0])
        translated = protected[0].replace("observa", "watches")
        self.assertEqual(restore([translated]), ["Goku watches Saitama."])
        with self.assertRaises(ValueError):
            restore(["A character watches."])

    def test_context_is_opt_in(self):
        project = {"title": "Teste", "concept": "Conceito completo único", "script": "Roteiro completo único",
                   "characters": [{"name": "Goku", "appearance": "Goku usa roupa laranja"}],
                   "shots": [{"start": 0, "end": 4, "action": "Goku observa a rua"}]}
        with patch.object(server, "translate_fields", side_effect=lambda fields: {"fields": fields}):
            prompt = server.technical_prompt(project)
            self.assertNotIn("Conceito completo único", prompt)
            self.assertNotIn("Roteiro completo único", prompt)
            self.assertIn("Goku observa a rua", prompt)
            self.assertNotIn("DFNAME", prompt)
            self.assertIn("Conceito completo único", server.technical_prompt({**project, "includeContext": True}))


if __name__ == "__main__":
    unittest.main()
