# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPurchaseRequest(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_emp = cls.env["res.users"].create(
            {
                "name": "PR Requester",
                "login": "pr_requester_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_user").id])],
            }
        )
        cls.user_approver = cls.env["res.users"].create(
            {
                "name": "PR Approver L1",
                "login": "pr_approver_l1_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_approver").id])],
            }
        )
        cls.user_manager = cls.env["res.users"].create(
            {
                "name": "PR Manager L2",
                "login": "pr_manager_l2_test",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("corp_base.group_corp_manager").id,
                            cls.env.ref("purchase.group_purchase_user").id,
                        ],
                    )
                ],
            }
        )
        cls.cost_center = cls.env["corp.cost.center"].create(
            {
                "code": "CC-TEST-PR",
                "name": "Test PR CC",
                "budget_limit": 20000000.0,
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Laptop Test",
                "purchase_ok": True,
                "standard_price": 12000000.0,
            }
        )
        cls.env["corp.approval.rule"].search([("document_type", "=", "purchase_request")]).write({"active": False})
        cls.rule_high = cls.env["corp.approval.rule"].create(
            {
                "name": "Test PR Rule L1 & L2",
                "sequence": 1,
                "document_type": "purchase_request",
                "min_amount": 0.0,
                "max_amount": 0.0,
                "approver_level1_id": cls.user_approver.id,
                "require_level2": True,
                "approver_level2_id": cls.user_manager.id,
            }
        )

    def _create_pr(self, user):
        return self.env["corp.purchase.request"].with_user(user).create(
            {
                "cost_center_id": self.cost_center.id,
                "justification": "Pengadaan pengujian unit test",
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product.id,
                            "name": self.product.name,
                            "quantity": 1.0,
                            "uom_id": self.product.uom_po_id.id,
                            "estimated_unit_price": 12000000.0,
                        },
                    )
                ],
            }
        )

    def test_pr_workflow_and_security(self):
        pr = self._create_pr(self.user_emp)
        pr.action_submit()
        self.assertEqual(pr.state, "to_approve_l1")

        # Cannot edit submitted PR
        with self.assertRaises(UserError):
            pr.write({"justification": "Diubah setelah submit"})

        # L1 approves -> moves to L2
        pr.with_user(self.user_approver).action_approve_l1()
        self.assertEqual(pr.state, "to_approve_l2")

        # L1 approver cannot reject an L2 PR via reject wizard
        wizard = self.env["corp.pr.reject.wizard"].with_user(self.user_approver).create(
            {"request_id": pr.id, "reason": "Coba tolak L2"}
        )
        with self.assertRaises(AccessError):
            wizard.action_confirm_reject()

        # L2 approves
        pr.with_user(self.user_manager).action_approve_l2()
        self.assertEqual(pr.state, "approved")

        # Requester cannot cancel approved PR
        with self.assertRaises(AccessError):
            pr.with_user(self.user_emp).action_cancel()
