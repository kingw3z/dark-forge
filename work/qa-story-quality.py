import unittest
from unittest.mock import patch
import server

PROJECT = {
    "concept": "Goku luta contra Saitama na Terra. Saitama lança um soco sério e Goku responde do espaço.",
    "style": "Anime 2D desenhado à mão", "setting": "Alternar os mundos de Dragon Ball e One-Punch Man",
    "duration": 40, "characters": [{"name":"Goku"}, {"name":"Saitama"}],
    "audio": "Música tensa e diálogos em japonês"
}

def shot(action):
    return {"action":action, "camera":"Câmera lateral fixa", "motion":"Movimento contínuo",
            "sound":"Vento", "size":"Plano geral"}

class StoryQuality(unittest.TestCase):
    def test_repeated_story_rejected(self):
        with self.assertRaises(ValueError):
            server.validate_shots([shot(PROJECT["concept"])] * 3, 3, PROJECT)

    def test_distinct_actions_accepted(self):
        shots = [shot("Goku avança pela rua enquanto Saitama mantém a guarda baixa."),
                 shot("Saitama gira o tronco e desfere o soco sério contra Goku."),
                 shot("Goku freia no espaço e concentra energia entre as mãos.")]
        server.validate_shots(shots, 3, PROJECT)

    def test_enrichment_is_editable_and_preserves_source(self):
        response = {"plans":{f"p{i}":{"staging":f"Encenação {i}", "location":"Terra", "transition":"Corte em movimento", "camera":"Câmera lateral fixa", "size":"Plano geral", "sound":"Vento"} for i in range(1,4)},
            "continuity":"Manter os personagens."}
        with patch.object(server, "call_model", return_value=response):
            result = server.enrich_concept(PROJECT, 3)
        self.assertIn("Plano 3:", result["brief"])
        self.assertIn("Encenação: Encenação 3", result["brief"])
        self.assertIn("Goku luta", PROJECT["concept"])

    def test_source_slots_keep_chronology(self):
        self.assertEqual(server.source_clauses("Saitama acerta Goku. Goku freia no espaço e lança um Kamehameha."),
                         ["Saitama acerta Goku.", "Goku freia no espaço", "lança um Kamehameha."])

    def test_future_actions_and_invented_locations_are_removed(self):
        slots = [{"source":"Saitama acerta Goku"}, {"source":"Goku lança Kamehameha no espaço"}]
        plans = [{"staging":"Goku lança Kamehameha na cidade inventada", "camera":"Close-up do Kamehameha",
                  "transition":"Corte para o espaço", "location":"Cidade inventada"},
                 {"staging":"Goku lança Kamehameha", "camera":"Plano geral lateral", "transition":"Corte final", "location":"Espaço"}]
        protected = server.protect_sequence(plans, slots, {"script":"Saitama acerta Goku. Goku lança Kamehameha no espaço."})
        self.assertNotIn("Kamehameha", protected[0]["staging"])
        self.assertNotIn("Cidade", protected[0]["location"])
        self.assertIn("Kamehameha", protected[1]["staging"])

    def test_direction_binds_actions_to_edited_plan(self):
        direction = "\n\n".join(f"Plano {i}: {action}\nBase: {action}\nEncenação: {motion}\nLocal: Terra\nCâmera: Câmera lateral fixa\nTipo: Plano geral\nSom: Vento\nTransição: Corte" for i,action,motion in [(1,"Goku avança pela rua","Guarda alta"),(2,"Goku freia no espaço","Braços abertos")])
        response = {"shots": [shot("Uma ação inventada para o primeiro plano"), shot("Outra ação inventada para o segundo plano")]}
        with patch.object(server, "call_model", return_value=response):
            result = server.generate("storyboard", {**PROJECT, "enriched":direction}, 2)
        self.assertIn("Goku avança pela rua", result["shots"][0]["action"])
        self.assertIn("Goku freia no espaço", result["shots"][1]["action"])

    def test_retries_bad_story(self):
        bad = {"shots":[shot(PROJECT["concept"])] * 3}
        good = {"shots":[shot("Goku avança pela rua enquanto Saitama mantém a guarda baixa."),
                         shot("Saitama gira o tronco e desfere o soco sério contra Goku."),
                         shot("Goku freia no espaço e concentra energia entre as mãos.")]}
        with patch.object(server, "call_model", side_effect=[bad, good]) as model:
            self.assertEqual(server.generate("storyboard", PROJECT, 3), good)
        self.assertEqual(model.call_count, 2)

if __name__ == "__main__":
    unittest.main()
