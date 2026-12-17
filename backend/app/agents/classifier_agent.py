from app.services.denial_classifier import classify_denial

def run_classifier_agent(claim: dict) -> dict:
    return classify_denial(
        claim.get("denial_code"),
        claim.get("denial_reason"),
    )
