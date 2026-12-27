"""Offline checks only: blueprint YAML/input structure and decision boundary model."""
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parent

class Loader(yaml.SafeLoader):
    pass

Loader.add_constructor("!input", lambda loader, node: ("INPUT", loader.construct_scalar(node)))

def eligible(minutes, active, cheap=True, enabled=True, available=True,
             valid_target=True, valid_minimum=True, pause=False, away=False, minimum=35, allow_unknown=True, preset_supported=True, new_window=True):
    return (enabled and cheap and available and valid_target and valid_minimum
            and preset_supported
            and ((minutes is None and allow_unknown and (active or new_window)) or (minutes is not None and minutes > 2 and (active or minutes >= minimum)))
            and not pause and not away)

class Preview(unittest.TestCase):
    def test_yaml_and_inputs(self):
        p = ROOT / "ember_iog_boost.yaml"
        data = yaml.load(p.read_text(), Loader=Loader)
        allowed = set(data["blueprint"]["input"])
        def traverse(value):
            if isinstance(value, tuple):
                self.assertIn(value[1], allowed)
            elif isinstance(value, dict):
                for item in value.values():
                    traverse(item)
            elif isinstance(value, list):
                for item in value:
                    traverse(item)
        traverse(data)
        for example in (ROOT / name for name in ["helpers.yaml","dashboard-card.yaml","cheap-end-template.yaml","fixture.yaml"]):
            yaml.safe_load(example.read_text())
        self.assertEqual(data["mode"], "queued")

    def test_timing_and_guards(self):
        cases = [
            ("long enough", True, dict(minutes=40, active=False)),
            ("exact minimum", True, dict(minutes=35, active=False)),
            ("short start", False, dict(minutes=34.99, active=False)),
            ("continue below minimum", True, dict(minutes=30, active=True)),
            ("continue three minutes", True, dict(minutes=3, active=True)),
            ("cutoff", False, dict(minutes=2, active=True)),
            ("unexpected end", False, dict(minutes=30, active=True, cheap=False)),
            ("expired end", False, dict(minutes=-100, active=True)),
            ("unknown end allowed", True, dict(minutes=None, active=False)),
            ("unknown after cutoff", False, dict(minutes=None, active=False, new_window=False)),
            ("unknown end denied", False, dict(minutes=None, active=True, allow_unknown=False)),
            ("unknown end but tariff lost", False, dict(minutes=None, active=True, cheap=False)),
            ("native preset unsupported", False, dict(minutes=60, active=False, preset_supported=False)),
            ("disabled", False, dict(minutes=60, active=True, enabled=False)),
            ("unavailable", False, dict(minutes=60, active=True, available=False)),
            ("overnight", False, dict(minutes=60, active=True, pause=True)),
            ("away", False, dict(minutes=60, active=True, away=True)),
            ("bad target", False, dict(minutes=60, active=True, valid_target=False)),
            ("bad minimum", False, dict(minutes=60, active=True, valid_minimum=False)),
        ]
        for name, expected, kwargs in cases:
            with self.subTest(name=name):
                self.assertEqual(eligible(**kwargs), expected)

if __name__ == "__main__":
    unittest.main()
