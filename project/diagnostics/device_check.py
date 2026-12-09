"""Look up a device by serial number. Stands in for the kind of internal script a
support team already has lying around. Sahayak runs it in a sandbox.

    python diagnostics/device_check.py TRBP24A0193
"""
import json
import re
import sys

MODELS = {"BL": "Tarang Buds Lite", "BP": "Tarang Buds Pro (ANC)", "BM": "Tarang Boom Mini speaker",
          "BX": "Tarang Boom Max speaker", "SH": "Tarang Studio headphones", "PB": "Tarang PowerBrick 20000 mAh"}
KNOWN_ISSUES = {
    ("BP", "24A"): {"firmware": "1.4.2", "latest_firmware": "1.6.0",
                    "known_issue": "Pairing drops and one earbud going silent on firmware below 1.5.0. "
                                   "Fixed by updating through the Tarang app."},
    ("PB", "25C"): {"known_issue": "Safety recall for batch 25C: stop using and hand over to the safety team."},
}


def main() -> int:
    if len(sys.argv) != 2 or not re.fullmatch(r"TR[A-Z0-9]{8}", sys.argv[1]):
        print("usage: device_check.py TR + 8 letters or digits", file=sys.stderr)
        return 2
    serial = sys.argv[1]
    model_code, batch = serial[2:4], serial[4:7]
    if model_code not in MODELS:
        print(f"unknown model code {model_code!r} in serial {serial}", file=sys.stderr)
        return 1
    result = {"serial": serial, "model": MODELS[model_code], "batch": batch, "known_issue": None}
    result.update(KNOWN_ISSUES.get((model_code, batch), {}))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
