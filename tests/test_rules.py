import unittest

from app.rules import adjudicate_claim, PLANS


def decide(**changes):
    terms = dict(items=[{"name": "Room rent", "amount": 20000},
                        {"name": "Surgeon fees", "amount": 60000},
                        {"name": "Pharmacy", "amount": 10000},
                        {"name": "Gloves", "amount": 1000}],
                 policy=PLANS["SMART"], age=45, sum_insured=500000, actual_room_rent=10000,
                 network=True, admission_date="2026-12-31", discharge_date="2027-01-02",
                 first_policy_start="2024-01-01", diagnosis="Fever")
    return adjudicate_claim(**{**terms, **changes})


class TestCoverage(unittest.TestCase):
    def test_first_month(self):
        self.assertEqual(decide(first_policy_start="2026-12-02")["decision"], "reject")
        self.assertEqual(decide(first_policy_start="2026-12-01")["payable_amount"], 50000)
        self.assertEqual(decide(first_policy_start="2026-12-02", diagnosis="Road accident")["payable_amount"], 50000)

    def test_specific_period(self):
        for diagnosis in ("Kidney stone", "Knee replacement", "Inguinal hernia", "Cataract", "Hysterectomy"):
            self.assertIn("3.2", decide(diagnosis=diagnosis, first_policy_start="2025-01-01")["decision_reason"])
            self.assertGreater(decide(diagnosis=diagnosis, first_policy_start="2024-12-31")["payable_amount"], 0)

    def test_uncertain_injury_and_accident_evidence(self):
        terms = dict(first_policy_start="2026-12-10", diagnosis="Fracture of radius")
        with self.assertRaisesRegex(ValueError, "accident evidence"):
            decide(**terms)
        self.assertGreater(decide(**terms, discharge_summary="Road traffic accident")["payable_amount"], 0)
        with self.assertRaisesRegex(ValueError, "clinical evidence"):
            decide(**terms, discharge_summary="No accident reported")

    def test_limits_and_exclusions(self):
        for plan, expected in zip(PLANS.values(), (40000, 35000, 24000)):
            self.assertEqual(decide(policy=plan, diagnosis="Cataract")["payable_amount"], expected)
        for diagnosis in ("Cosmetic surgery", "Self-inflicted injury", "Treatment outside India"):
            self.assertEqual(decide(diagnosis=diagnosis)["payable_amount"], 0)
        self.assertEqual(decide(diagnosis="Bilateral cataracts")["payable_amount"], 50000)
        self.assertEqual(decide(policy=PLANS["FAMILY"], sum_insured=20000)["payable_amount"], 20000)
