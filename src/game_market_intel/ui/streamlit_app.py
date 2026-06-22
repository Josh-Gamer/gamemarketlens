"""Runnable Streamlit interface for the first vertical slice."""

import streamlit as st
from pydantic import ValidationError

from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_sample_analysis,
)


def main() -> None:
    st.set_page_config(page_title="Game Market Intelligence", layout="wide")
    st.title("Game Market Intelligence")
    st.caption(
        "Offline Phase 1 demo: bundled inputs, stable evidence IDs, and a "
        "deterministic mock summary."
    )

    if st.button("Run sample analysis", type="primary"):
        try:
            st.session_state["analysis_result"] = run_sample_analysis()
        except (OSError, ValueError, ValidationError, AnalysisPipelineError) as exc:
            st.error(f"The sample analysis could not be completed: {exc}")

    result = st.session_state.get("analysis_result")
    if result is None:
        st.info("Run the bundled Hades sample to generate the first cited brief.")
        return

    competitor_metric, feedback_metric = st.columns(2)
    competitor_metric.metric("Competitor records", len(result.project.competitors))
    feedback_metric.metric(
        "Player-feedback records", len(result.project.player_feedback)
    )

    st.subheader("Mock cited competitor summary")
    st.write(result.summary.overview)
    for claim in result.summary.claims:
        st.write(f"- {claim.text}")
        st.caption("Evidence: " + ", ".join(claim.evidence_ids))

    with st.expander("Inspect normalized inputs and evidence IDs"):
        st.json(result.project.model_dump(mode="json"))

    st.download_button(
        "Export Markdown",
        data=result.markdown,
        file_name="hades-competitor-brief.md",
        mime="text/markdown",
    )

    st.divider()
    st.subheader("Markdown report preview")
    st.markdown(result.markdown)


if __name__ == "__main__":
    main()
