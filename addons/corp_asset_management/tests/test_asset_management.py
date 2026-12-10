# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAssetManagement(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_emp = cls.env["res.users"].create(
            {
                "name": "Asset Viewer",
                "login": "asset_viewer_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_user").id])],
            }
        )
        cls.user_approver = cls.env["res.users"].create(
            {
                "name": "Asset Staff",
                "login": "asset_staff_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_approver").id])],
            }
        )
        cls.employee = cls.env["hr.employee"].create({"name": "Karyawan Aset Test"})
        cls.category = cls.env["corp.asset.category"].create(
            {
                "code": "CAT-TST",
                "name": "Kategori Test",
                "maintenance_interval_days": 30,
            }
        )
        cls.asset = cls.env["corp.asset"].create(
            {
                "name": "ThinkPad Test",
                "category_id": cls.category.id,
            }
        )

    def test_assignment_and_maintenance_guards(self):
        # Invalid return date before assigned date
        with self.assertRaises(ValidationError):
            self.env["corp.asset.assignment"].create(
                {
                    "asset_id": self.asset.id,
                    "employee_id": self.employee.id,
                    "date_assigned": date(2026, 5, 10),
                    "expected_return_date": date(2026, 5, 1),
                }
            )

        assignment = self.env["corp.asset.assignment"].with_user(self.user_approver).create(
            {
                "asset_id": self.asset.id,
                "employee_id": self.employee.id,
                "condition_out": "fair",
            }
        )

        # Regular user cannot handover
        with self.assertRaises(AccessError):
            assignment.with_user(self.user_emp).action_handover()

        assignment.action_handover()
        self.assertEqual(self.asset.state, "assigned")
        self.assertEqual(self.asset.condition, "fair")

        # Cannot delete active assignment
        with self.assertRaises(UserError):
            assignment.unlink()

        # Parallel maintenance blocked and condition_after applied
        m1 = self.env["corp.asset.maintenance"].with_user(self.user_approver).create(
            {"asset_id": self.asset.id, "description": "Servis 1", "condition_after": "poor"}
        )
        m2 = self.env["corp.asset.maintenance"].with_user(self.user_approver).create(
            {"asset_id": self.asset.id, "description": "Servis 2"}
        )
        m1.action_start()
        with self.assertRaises(UserError):
            m2.action_start()

        m1.action_done()
        self.assertEqual(self.asset.condition, "poor")
        self.assertEqual(self.asset.state, "assigned")
