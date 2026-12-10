# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCorpBase(TransactionCase):
    def test_approval_rule_no_gap_at_threshold(self):
        rule_model = self.env["corp.approval.rule"]
        rule_exact = rule_model.get_matching_rule("purchase_request", amount=10000000.0)
        self.assertTrue(rule_exact)
        self.assertFalse(rule_exact.require_level2)

        rule_fraction = rule_model.get_matching_rule("purchase_request", amount=10000000.50)
        self.assertTrue(rule_fraction)
        self.assertTrue(rule_fraction.require_level2)

        rule_high = rule_model.get_matching_rule("purchase_request", amount=15000000.0)
        self.assertTrue(rule_high)
        self.assertTrue(rule_high.require_level2)

    def test_cost_center_negative_budget_blocked(self):
        with self.assertRaises(ValidationError):
            self.env["corp.cost.center"].create(
                {
                    "code": "CC-NEG",
                    "name": "Negative Budget",
                    "budget_limit": -1.0,
                }
            )
