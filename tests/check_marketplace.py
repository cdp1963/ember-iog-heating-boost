"""Run the installed 2026.12 Marketplace's local manifest/ref checks.

This is intentionally not a GitHub installation or catalogue review. It
checks the written candidate files using the same validation functions as
the current Marketplace, with no credentials/network operations.
"""

import json
from pathlib import Path

from homeassistant import components
from homeassistant.components.marketplace.repositories.integration import (
    _check_loadable_manifest,
    _validated_domain,
)
from homeassistant.components.marketplace.utils.validate import (
    INTEGRATION_MANIFEST_VALUES,
    REPOSITORY_MANIFEST_VALUES,
    is_valid_ref,
)

root = Path(__file__).resolve().parents[1]
folder = root / "custom_components" / "ember_iog_boost"
manifest = json.loads((folder / "manifest.json").read_text())
domain = _validated_domain(manifest["domain"])
assert domain == folder.name
assert not (Path(components.__file__).parent / domain / "manifest.json").exists()
_check_loadable_manifest(folder, domain)
assert is_valid_ref("v" + manifest["version"])
for key, validator in INTEGRATION_MANIFEST_VALUES.items():
    if key in manifest:
        validator(manifest[key])
for key, value in json.loads((root / "hacs.json").read_text()).items():
    if key in REPOSITORY_MANIFEST_VALUES:
        REPOSITORY_MANIFEST_VALUES[key](value)
print(
    "PASS: actual 2026.12 Marketplace domain, built-in collision, installed manifest, version, ref and repository metadata validators"
)
