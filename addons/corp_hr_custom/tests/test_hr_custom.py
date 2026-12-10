# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestHrCustom(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_emp = cls.env["res.users"].create(
            {
                "name": "HR Employee User",
                "login": "hr_emp_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_user").id])],
            }
        )
        cls.user_approver = cls.env["res.users"].create(
            {
                "name": "HR Approver User",
                "login": "hr_approver_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_approver").id])],
            }
        )
        cls.user_manager = cls.env["res.users"].create(
            {
                "name": "HR Manager User",
                "login": "hr_manager_test",
                "groups_id": [(6, 0, [cls.env.ref("corp_base.group_corp_manager").id])],
            }
        )
        cls.emp = cls.env["hr.employee"].create(
            {
                "name": "Budi Test",
                "user_id": cls.user_emp.id,
            }
        )
        cls.approver_emp = cls.env["hr.employee"].create(
            {
                "name": "Approver Test",
                "user_id": cls.user_approver.id,
            }
        )

    def test_leave_security_overlap_and_cross_month_slip(self):
        leave = self.env["corp.hr.leave.request"].with_user(self.user_emp).create(
            {
                "employee_id": self.emp.id,
                "leave_type": "unpaid",
                "date_from": date(2026, 1, 30),
                "date_to": date(2026, 2, 2),
                "reason": "Cuti lintas bulan",
            }
        )
        leave.action_submit()

        # Employee cannot self-approve
        with self.assertRaises(AccessError):
            leave.with_user(self.user_emp).action_approve()

        # Overlapping leave blocked
        with self.assertRaises(ValidationError):
            self.env["corp.hr.leave.request"].with_user(self.user_emp).create(
                {
                    "employee_id": self.emp.id,
                    "leave_type": "annual",
                    "date_from": date(2026, 2, 1),
                    "date_to": date(2026, 2, 3),
                    "reason": "Overlap",
                }
            )

        # Approver approves
        leave.with_user(self.user_approver).action_approve()
        self.assertEqual(leave.state, "approved")

        # Cannot unlink approved leave
        with self.assertRaises(UserError):
            leave.with_user(self.user_emp).unlink()

        # Cross-month slip calculation: 2 days in Jan (30, 31) and 2 days in Feb (1, 2)
        slip_jan = self.env["corp.hr.monthly.slip"].with_user(self.user_manager).create(
            {
                "employee_id": self.emp.id,
                "period_start": date(2026, 1, 1),
                "period_end": date(2026, 1, 31),
                "base_salary": 5000000.0,
            }
        )
        slip_jan.action_compute_sheet()
        self.assertEqual(slip_jan.leave_days, 2.0)
        self.assertEqual(slip_jan.unpaid_leave_days, 2.0)

        slip_feb = self.env["corp.hr.monthly.slip"].with_user(self.user_manager).create(
            {
                "employee_id": self.emp.id,
                "period_start": date(2026, 2, 1),
                "period_end": date(2026, 2, 28),
                "base_salary": 5000000.0,
            }
        )
        slip_feb.action_compute_sheet()
        self.assertEqual(slip_feb.leave_days, 2.0)
        self.assertEqual(slip_feb.unpaid_leave_days, 2.0)

        # Duplicate overlapping slip blocked
        with self.assertRaises(ValidationError):
            self.env["corp.hr.monthly.slip"].with_user(self.user_manager).create(
                {
                    "employee_id": self.emp.id,
                    "period_start": date(2026, 2, 15),
                    "period_end": date(2026, 3, 15),
                }
            )

    def test_overtime_hourly_rate_locked_and_self_approval_blocked(self):
        # Regular employee cannot inflate hourly_rate on create
        ot = self.env["corp.hr.overtime"].with_user(self.user_emp).create(
            {
                "employee_id": self.emp.id,
                "date_overtime": date(2026, 1, 15),
                "day_type": "weekday",
                "hours": 2.0,
                "hourly_rate": 999999.0,
                "work_description": "Deploy malam",
            }
        )
        self.assertEqual(ot.hourly_rate, 50000.0)

        # Regular employee cannot edit hourly_rate on write
        with self.assertRaises(AccessError):
            ot.with_user(self.user_emp).write({"hourly_rate": 250000.0})

        # Approver cannot approve their own overtime
        own_ot = self.env["corp.hr.overtime"].with_user(self.user_approver).create(
            {
                "employee_id": self.approver_emp.id,
                "date_overtime": date(2026, 1, 16),
                "day_type": "weekend",
                "hours": 3.0,
                "work_description": "Support akhir pekan",
            }
        )
        own_ot.action_submit()
        with self.assertRaises(AccessError):
            own_ot.with_user(self.user_approver).action_approve()
