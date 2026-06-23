"""Runnable Streamlit interface for the offline Phase 2A slice."""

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
        "Phase 2B demo: offline mock mode by default, with an optional OpenAI "
        "competitor-summary provider configured through environment variables."
    )

    if st.button("Run sample analysis", type="primary"):
        try:
            st.session_state["analysis_result"] = run_sample_analysis()
        except (OSError, ValueError, ValidationError, AnalysisPipelineError) as exc:
            st.error(f"The sample analysis could not be completed: {exc}")

    result = st.session_state.get("analysis_result")
    if result is None:
        st.info("Run the bundled Hades sample to generate the cited offline brief.")
        return

    competitor_metric, feedback_metric, theme_metric = st.columns(3)
    competitor_metric.metric("Competitor records", len(result.project.competitors))
    feedback_metric.metric(
        "Player-feedback records", len(result.project.player_feedback)
    )
    theme_metric.metric("Player-feedback themes", len(result.player_feedback_themes))

    provider_label = "Mock" if result.summary.provider == "mock" else "OpenAI"
    st.subheader(f"{provider_label} cited competitor summary")
    st.caption(
        f"Provider: {result.summary.provider} | Model: {result.summary.model} | "
        f"Prompt contract: {result.summary.prompt_version}"
    )
    st.write(result.summary.overview)
    for claim in result.summary.claims:
        st.write(f"- {claim.text}")
        st.caption("Evidence: " + ", ".join(claim.evidence_ids))

    st.subheader("Player feedback themes (analysis/inference)")
    st.info(
        "Themes and sentiment labels are deterministic inferences from the "
        "supplied sample, not observed facts or representative measurements."
    )
    for theme in result.player_feedback_themes:
        st.markdown(f"**{theme.title}**")
        st.caption(
            "Classification: analysis/inference | "
            f"Inferred sentiment: {theme.sentiment}"
        )
        st.write(theme.analysis)
        st.caption("Evidence: " + ", ".join(theme.evidence_ids))

    with st.expander("Inspect normalized inputs and evidence IDs"):
        st.json(result.project.model_dump(mode="json"))

    markdown_download, json_download = st.columns(2)
    markdown_download.download_button(
        "Export Markdown",
        data=result.markdown,
        file_name="hades-market-intelligence-brief.md",
        mime="text/markdown",
    )
    json_download.download_button(
        "Export JSON",
        data=result.json_export,
        file_name="hades-market-intelligence-brief.json",
        mime="application/json",
    )

    st.divider()
    st.subheader("Markdown report preview")
    st.markdown(result.markdown)


if __name__ == "__main__":
    main()
