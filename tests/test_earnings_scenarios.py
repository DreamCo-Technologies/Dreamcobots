import unittest

from buddy.hustles.earnings_scenarios import calculate_earnings_scenario


class EarningsScenarioTests(unittest.TestCase):
    def test_two_closed_deals_with_split_and_costs(self):
        result = calculate_earnings_scenario(
            closed_deals_per_month=2,
            average_collected_fee=5000,
            partner_split_percent=50,
            monthly_operating_costs=750,
            one_time_setup_costs=250,
        )
        self.assertEqual(result["gross_collected_fees"], 10000)
        self.assertEqual(result["partner_share"], 5000)
        self.assertEqual(result["pre_tax_operating_contribution"], 4250)
        self.assertEqual(result["first_month_pre_tax_contribution"], 4000)
        self.assertTrue(result["not_a_forecast"])

    def test_no_closed_deals_means_no_collected_fee_income(self):
        result = calculate_earnings_scenario(
            closed_deals_per_month=0, average_collected_fee=10000,
        )
        self.assertEqual(result["gross_collected_fees"], 0)

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            calculate_earnings_scenario(closed_deals_per_month=-1, average_collected_fee=5000)
        with self.assertRaises(ValueError):
            calculate_earnings_scenario(closed_deals_per_month=1, average_collected_fee=float("nan"))
        with self.assertRaises(ValueError):
            calculate_earnings_scenario(
                closed_deals_per_month=1, average_collected_fee=5000, partner_split_percent=101,
            )


if __name__ == "__main__":
    unittest.main()
