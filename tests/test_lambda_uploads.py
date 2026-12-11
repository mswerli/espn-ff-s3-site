import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAMBDA_SRC = (ROOT / "lambda_function.py").read_text()
TEMPLATE = (ROOT / "template.yaml").read_text()


def root_upload_names(src):
    # Uploads without key= land at the bucket root and need their own IAM entry.
    return set(re.findall(r'_upload_(?:csv|json)\([^,()]+, "([^"]+)", bucket\)', src))


def allowed_put_names(template):
    return set(re.findall(r'arn:aws:s3:::\$\{SiteBucketName\}/([\w.]+)"', template))


def test_root_upload_names_finds_pick_files():
    assert {"draft_pick_value.csv", "waiver_pickup_value.csv"} <= root_upload_names(LAMBDA_SRC)


def test_every_root_upload_is_allowed_by_the_lambda_role():
    missing = root_upload_names(LAMBDA_SRC) - allowed_put_names(TEMPLATE)
    assert not missing, f"add to template.yaml PutObject list: {sorted(missing)}"


def test_acquisition_mix_is_not_a_lambda_step():
    assert '"acquisition_mix"' not in LAMBDA_SRC


def lambda_step_names(src):
    return set(re.findall(r'^    "(\w+)": lambda ', src, re.M))


def scheduled_steps(template):
    return {step for steps in re.findall(r'"steps": \[([^\]]*)\]', template)
            for step in re.findall(r'"(\w+)"', steps)}


def test_scheduled_steps_include_rankings():
    assert {"draft_value", "waiver_value", "drop_value"} <= scheduled_steps(TEMPLATE)


def test_every_scheduled_step_is_a_lambda_step():
    assert scheduled_steps(TEMPLATE) <= lambda_step_names(LAMBDA_SRC)
