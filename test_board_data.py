import unittest
from unittest.mock import patch
import agent,engine,providers
class BoardData(unittest.TestCase):
  def test_assumption_consistent(self):
    m,s=engine.demo()
    cooked=agent.cooked(m,s,"steady","demo")
    self.assertEqual(cooked["fx"],{"clp_per_cny":154,"kind":"screening_assumption"})
    self.assertEqual(cooked["rows"][0]["economy"]["costs"]["1688货价"],8*cooked["fx"]["clp_per_cny"])
  def test_image_allow_list_and_pass_through(self):
    source="https://http2.mlstatic.com/D_NQ_NP_998877-MLC1234-O.webp"
    for url in ["https://fake.invalid/a.png","https://http2.mlstatic.com.evil.invalid/a.png",source+"?secret=x","http://http2.mlstatic.com/a.jpg"]:
      self.assertEqual(providers.thumbnail(url),"")
    with patch("providers.call",return_value={"results":[{"id":"MLC1234","title":"束线带","price":15000,"currency_id":"CLP","permalink":"https://www.mercadolibre.cl/test","secure_thumbnail":source}]}):
      m=providers.market("test","fake")
    self.assertEqual(agent.cooked(m,[],"steady","market")["rows"][0]["thumbnail"],source)
