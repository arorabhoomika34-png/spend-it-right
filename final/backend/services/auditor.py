"""Campaign Auditor: goal-specific content fit and review decision."""

from sklearn.metrics.pairwise import cosine_similarity

from services.store import Store


def classify_fit(percentile: float) -> str:
    if percentile >= 80:
        return "Strong"
    elif percentile >= 50:
        return "Moderate"
    return "Weak"


def calculate_dynamic_brand_fit(store: Store, goal: str):
    # Convert the manager's goal into the same TF-IDF space
    campaign_vector = store.brand_vectorizer.transform([goal])

    similarities = cosine_similarity(
        store.creator_vectors, campaign_vector
    ).flatten()

    fit_df = store.creator_content[["channel_id"]].copy()
    fit_df["brand_similarity"] = similarities

    # Relative ranking within the candidate creator pool
    fit_df["fit_percentile"] = (
        fit_df["brand_similarity"].rank(method="average", pct=True) * 100
    )
    fit_df["brand_fit"] = fit_df["fit_percentile"].apply(classify_fit)

    return fit_df


def auditor_decision(row) -> str:
    if row["review_risk"] == "High":
        return "Manual review"

    if row["brand_fit"] == "Strong" and row["review_risk"] == "Low":
        return "Recommended"

    if row["brand_fit"] == "Strong" and row["review_risk"] == "Medium":
        return "Recommended with review"

    if row["brand_fit"] == "Weak":
        return "Low campaign fit"

    return "Consider"
