import unittest
from app.tools.mcp_gateway import MCPGateway, MCPTool
from app.kernel.gate import Kernel, EffectRequest


class MCPGatewayTests(unittest.TestCase):
    def setUp(self):
        self.gw = MCPGateway()
        self.kernel = Kernel()

    def test_list_tools(self):
        names = {t["name"] for t in self.gw.list_tools()}
        self.assertEqual(names, {"local.read", "local.list", "local.health"})

    def test_invoke_allowed(self):
        allowed, _ = self.kernel.authorize_effect(
            EffectRequest("t", "read", "local.read", True, True, False, True)
        )
        result = self.gw.invoke("local.read", {"title": "Fonte"}, allow=allowed)
        self.assertTrue(result.ok)
        self.assertEqual(result.output["status"], "READ")
        self.assertFalse(result.external)

    def test_invoke_denied_by_kernel(self):
        result = self.gw.invoke("local.read", {"title": "x"}, allow=False)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "KERNEL_DENY")

    def test_unknown_tool(self):
        result = self.gw.invoke("remote.delete", {}, allow=True)
        self.assertEqual(result.reason, "TOOL_NOT_REGISTERED")

    def test_rejects_effectful_registration(self):
        with self.assertRaises(ValueError):
            self.gw.register(MCPTool("bad", "x", "write", {}, lambda i: {}))


if __name__ == "__main__":
    unittest.main()
