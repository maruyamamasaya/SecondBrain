import io,json,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from botocore.exceptions import ClientError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import worker_observability as log

class ObservabilityTests(unittest.TestCase):
    def events(self,output):return [json.loads(x) for x in output.getvalue().splitlines()]

    def test_denied_transaction_identifies_operation_without_values_or_messages(self):
        secret='private body and secret-token'
        exc=ClientError({'Error':{'Code':'AccessDeniedException','Message':secret},
            'ResponseMetadata':{'HTTPStatusCode':400},
            'CancellationReasons':[{'Code':'None'},{'Code':'ConditionalCheckFailed','Message':secret,'Item':{'body':secret}}]},'TransactWriteItems')
        actions=[{'Put':{'Item':{'pk':'POSTS','body':secret}}},
            {'Delete':{'Key':{'pk':'DOMAIN_REPORT_PENDING','sk':secret}}},
            {'Put':{'Item':{'pk':secret,'body':secret}}}]
        with patch('sys.stdout',new_callable=io.StringIO) as output:log.failure('report_commit',exc,'2026-11-23-232',actions)
        row=self.events(output)[0]
        self.assertEqual(row['awsErrorCode'],'AccessDeniedException')
        self.assertEqual(row['operations'][1],{'index':1,'operation':'Delete','partition':'DOMAIN_REPORT_PENDING','cancellationCode':'ConditionalCheckFailed'})
        self.assertEqual(row['operations'][2]['partition'],'other')
        self.assertNotIn(secret,output.getvalue())

    def test_every_early_return_is_logged_without_event_payload(self):
        event={'scheduledAt':'2026-11-23T10:00:00Z','token':'secret','body':'private'}
        expected={'state':'resting','body':'private'}
        with patch('sys.stdout',new_callable=io.StringIO) as output:
            result=log.observe(event,SimpleNamespace(aws_request_id='a123-b456'),lambda:expected)
        self.assertIs(result,expected)
        rows=self.events(output);self.assertEqual([r['event'] for r in rows],['worker_started','worker_completed'])
        self.assertEqual(rows[-1]['state'],'resting');self.assertEqual(rows[-1]['requestId'],'a123-b456')
        self.assertNotIn('private',output.getvalue());self.assertNotIn('secret',output.getvalue())

    def test_unhandled_error_keeps_original_exception_and_records_location(self):
        exc=TypeError('private API data')
        def fail():raise exc
        with patch('sys.stdout',new_callable=io.StringIO) as output:
            with self.assertRaises(TypeError) as caught:log.observe({},None,fail)
        self.assertIs(caught.exception,exc)
        rows=self.events(output);self.assertEqual(rows[-1]['state'],'unhandled_error')
        self.assertTrue(rows[1]['frames']);self.assertEqual(rows[1]['errorType'],'TypeError')
        self.assertNotIn('private API data',output.getvalue())

    def test_logging_failure_does_not_change_result(self):
        with patch('builtins.print',side_effect=OSError('full')):
            self.assertEqual(log.observe({},None,lambda:{'state':'posted'}),{'state':'posted'})

if __name__=='__main__':unittest.main()
