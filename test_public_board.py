import unittest
import engine,agent
class PublicVolume(unittest.TestCase):
 def test_tagged_evidence_and_cards(self):
  rows,leads=engine.public_board()
  self.assertEqual(len(rows),30)
  self.assertEqual(len({r["id"] for r in rows}),30)
  published=agent.cooked(rows,leads,"steady","public")["rows"]
  counts=[x["public_volume"]["floor"] for x in published if x["public_volume"]]
  self.assertEqual(len(counts),18)
  self.assertIn(5000,counts)
  self.assertTrue(all(r["economy"] is None for r in published))
