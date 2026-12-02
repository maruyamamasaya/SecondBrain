import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bootstrap_owner


class OwnerBootstrapTests(unittest.TestCase):
    def args(self):
        return ["bootstrap_owner.py", "--profile", "test", "--account", "000000000000", "--email", "owner@example.invalid", "--invite"]

    def result(self, stdout="", code=0, stderr=""):
        return subprocess.CompletedProcess([], code, stdout, stderr)

    def test_empty_get_item_output_allows_initial_invite_without_handling_password(self):
        outputs = {"TableName": "table", "UserPoolId": "pool", "AdminUrl": "https://example.invalid/index.html"}
        results = [self.result('{"Account":"000000000000"}'), self.result(),
                   self.result(code=254, stderr="UserNotFoundException"),
                   self.result('{"User":{"Attributes":[{"Name":"sub","Value":"owner-sub"}]}}'), self.result()]
        with patch.object(sys, "argv", self.args()), patch.object(Path, "read_text", return_value=json.dumps(outputs)), \
             patch.object(subprocess, "run", side_effect=results) as run, \
             contextlib.redirect_stdout(io.StringIO()):
            bootstrap_owner.main()
        creation = json.loads(run.call_args_list[3].args[0][-1])
        self.assertNotIn("TemporaryPassword", creation)
        self.assertNotIn("MessageAction", creation)
        self.assertEqual(creation["DesiredDeliveryMediums"], ["EMAIL"])
        binding = json.loads(run.call_args_list[4].args[0][-1])
        self.assertEqual(binding["Item"]["subject"]["S"], "owner-sub")
        self.assertEqual(binding["ConditionExpression"], "attribute_not_exists(pk)")

    def test_existing_owner_does_not_resend_invite_or_replace_subject(self):
        outputs = {"TableName": "table", "UserPoolId": "pool", "AdminUrl": "https://example.invalid/index.html"}
        results = [self.result('{"Account":"000000000000"}'), self.result('{"Item":{"subject":{"S":"existing"}}}')]
        with patch.object(sys, "argv", self.args()), patch.object(Path, "read_text", return_value=json.dumps(outputs)), \
             patch.object(subprocess, "run", side_effect=results) as run, contextlib.redirect_stdout(io.StringIO()):
            bootstrap_owner.main()
        self.assertEqual(run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
