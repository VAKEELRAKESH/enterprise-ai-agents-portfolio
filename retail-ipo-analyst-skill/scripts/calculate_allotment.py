import sys
import json
import argparse

def calculate_probability(total_retail_shares, lot_size, retail_subscription_multiple):
    """
    Calculates the probability of retail allotment based on SEBI's minimum lot allocation rules.
    """
    try:
        # 1. Total available lots
        total_lots_available = total_retail_shares / lot_size
        
        # 2. Total applications received (assuming 1 lot per application for worst-case retail math)
        total_applications = total_lots_available * retail_subscription_multiple
        
        # 3. Probability calculation
        if retail_subscription_multiple <= 1:
            probability = 100.0  # Guaranteed allotment
            allotment_status = "Guaranteed"
        else:
            # If oversubscribed, it's a lottery. Probability = Available Lots / Total Applications
            probability = (total_lots_available / total_applications) * 100
            allotment_status = "Lottery"

        result = {
            "total_lots_available": int(total_lots_available),
            "estimated_total_applications": int(total_applications),
            "allotment_probability_percentage": round(probability, 2),
            "allotment_status": allotment_status,
            "status": "success"
        }
        print(json.dumps(result))
        sys.exit(0)

    except Exception as e:
        error_result = {"status": "error", "message": str(e)}
        print(json.dumps(error_result))
        sys.exit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Calculate IPO Allotment Probability")
    parser.add_argument("--shares", type=int, required=True, help="Total retail shares offered")
    parser.add_argument("--lot_size", type=int, required=True, help="Number of shares per lot")
    parser.add_argument("--subscription", type=float, required=True, help="Current retail subscription multiple (e.g., 5.5 for 5.5x)")
    
    args = parser.parse_args()
    calculate_probability(args.shares, args.lot_size, args.subscription)
