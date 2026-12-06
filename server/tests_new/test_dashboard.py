import unittest
from server.api_routes import create_app
class DashboardTests(unittest.TestCase):
 def test_page_served_with_security_headers(self):
  c=create_app(None,"s").test_client(); r=c.get("/")
  self.assertEqual(r.status_code,200); self.assertIn(b"Neon Sentinel",r.data); self.assertIn(b'src="/assets/app.js"',r.data)
  csp=r.headers["Content-Security-Policy"]
  self.assertIn("frame-ancestors 'none'",csp); self.assertNotIn("unsafe-inline",csp); self.assertEqual(r.headers["X-Content-Type-Options"],"nosniff")
  r.close()
  for a in ("app.js","style.css"): r=c.get("/assets/"+a); self.assertEqual(r.status_code,200); r.close()
  self.assertEqual(c.get("/assets/index.html").status_code,404); self.assertEqual(c.get("/assets/..%2fapi_routes.py").status_code,404)
if __name__=="__main__": unittest.main()
