import unittest
from server.api_routes import create_app
class DashboardTests(unittest.TestCase):
 def test_page_served_with_security_headers(self):
  r=create_app(None,"s").test_client().get("/")
  self.assertEqual(r.status_code,200); self.assertIn(b"Neon Sentinel",r.data)
  self.assertIn("frame-ancestors 'none'",r.headers["Content-Security-Policy"]); self.assertEqual(r.headers["X-Content-Type-Options"],"nosniff")
  r.close()
if __name__=="__main__": unittest.main()
