import unittest
from unittest.mock import patch
from local_review import model_note
import providers as p
class AiReview(unittest.TestCase):
 def test_model_uses_only_pin_and_bounds(self):
  with patch.dict("os.environ",{"MELI_QWEN_BASE_URL":"http://127.0.0.1:8000/v1","MELI_QWEN_MODEL":"local/qwen"},clear=True),patch("providers.call",return_value={"choices":[{"message":{"content":"包装数量待核"}}]}) as call:
   self.assertIn("包装数量待核",model_note({"title":"理线夹","offers":[],"token":"secret","url":"https://outside.invalid"}))
   request=call.call_args.args[0]
   self.assertEqual(request.full_url,"http://127.0.0.1:8000/v1/chat/completions")
   self.assertNotIn(b"secret",request.data)
   self.assertNotIn(b"outside.invalid",request.data)
 def test_denies_remote(self):
  with patch.dict("os.environ",{"MELI_QWEN_BASE_URL":"https://outside.invalid/v1","MELI_QWEN_MODEL":"local/qwen"},clear=True):
   with self.assertRaises(p.Issue):model_note({})
