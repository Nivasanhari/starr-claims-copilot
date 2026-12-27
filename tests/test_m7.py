
import unittest

from app.rules import adjudicate_claim


class TestM7(unittest.TestCase):

    def compare(
        self, policy, age, network,
        daycare, room_rent,
        expected_before, expected_after
    ):

        items = [
            {
                "name": "Doctor visit charges",
                "amount": 20000
            },
            {
                "name": "Pharmacy",
                "amount": 30000
            }
        ]

        amounts = []

        for year in [2026, 2027]:

            admission = (
                "2026-12-31" if year == 2026
                else "2027-01-01"
            )

            discharge = admission if daycare else "2027-01-03"

            result = adjudicate_claim(
                items=items,
                policy=policy,
                age=age,
                sum_insured=500000,
                actual_room_rent=room_rent,
                admission_date=admission,
                discharge_date=discharge,
                network=network
            )

            amounts.append(result["payable_amount"])

            expected_type = (
                "daycare"
                if daycare and year == 2027
                else "inpatient"
            )

            self.assertEqual(
                result["claim_type"], expected_type
            )

        self.assertEqual(amounts[0], expected_before)
        self.assertEqual(amounts[1], expected_after)

        print(
            f"\nBefore: {amounts[0]}, "
            f"After: {amounts[1]}"
        )

    def test_daycare(self):
        self.compare(
            "Starr Senior Care",
            65, True, True, 10000,
            32000, 40000
        )

    def test_non_network_senior(self):
        self.compare(
            "Starr Senior Care",
            65, False, False, 5000,
            40000, 35000
        )

    def test_daycare_non_network(self):
        self.compare(
            "Starr Smart Health",
            65, False, True, 10000,
            36000, 37500
        )

    def test_family_non_network(self):
        self.compare(
            "Starr Family Floater",
            45, False, False, 5000,
            50000, 42500
        )

    def test_same_day_cutoff(self):
        self.compare(
            "Starr Smart Health",
            45, True, True, 10000,
            40000, 50000
        )


    def test_additional_scenarios(self):
        from tests.test_rules import decide
        for label, changes, expected in (
            ("Explicit day-care", dict(discharge_summary="Day-care surgery"), [50000, 90000]),
            ("Daycare senior", dict(discharge_summary="Daycare", policy="Starr Senior Care",
                                    network=False), [40000, 63000]),
            ("Cataract at 61", dict(age=61, diagnosis="Cataract", network=False), [36000, 30000]),
            ("Family inpatient", dict(policy="Starr Family Floater", network=False), [58000, 49300]),
            ("Network birthday", dict(age=61), [45000, 45000]),
        ):
            with self.subTest(label=label):
                actual = [decide(admission_date=day, **changes)["payable_amount"]
                          for day in ("2026-12-31", "2027-01-01")]
                print(label, actual)
                self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
