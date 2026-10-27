from __future__ import annotations

from typing import Any

import streamlit as st


def render_quality_report(report: dict[str, Any]) -> None:
    with st.container(border=True):
        st.subheader("Quality Center", divider="blue")
        score_column, description_column = st.columns([1, 3])
        score_column.metric(f"{report['score_label']}", f"{report['score']}/100")
        description_column.caption(
            f"{report['scored_checks']} de {report['total_checks']} checks avaliados. "
            f"{report['scoring']}"
        )

        for check in report["checks"]:
            if check["status"] == "passed":
                st.success(f"{check['label']} · {check['details']}")
            elif check["status"] == "failed":
                st.error(f"{check['label']} · {check['details']}")
            else:
                st.warning(f"{check['label']} · Não avaliado. {check['details']}")

        profiles = report.get("profiles", [])
        if not profiles:
            return

        st.markdown("**Data profiling**")
        st.caption(
            "Nulos e duplicatas são indicadores informativos e não reduzem o score "
            "sem uma regra de qualidade declarada no contrato."
        )
        for profile in profiles:
            with st.expander(
                f"{profile['filename']} · "
                f"{profile['rows']:,} linhas × {profile['columns']} colunas".replace(
                    ",", "."
                )
            ):
                metrics = st.columns(4)
                metrics[0].metric(
                    "Linhas",
                    f"{profile['rows']:,}".replace(",", "."),
                )
                metrics[1].metric("Colunas", profile["columns"])
                metrics[2].metric(
                    "Nulos",
                    f"{profile['null_cells']:,}".replace(",", "."),
                    f"{profile['null_percent']:.2f}%",
                )
                metrics[3].metric(
                    "Duplicados",
                    f"{profile['duplicate_rows']:,}".replace(",", "."),
                    f"{profile['duplicate_percent']:.2f}%",
                )
                for label, amount in (
                    ("Células nulas", profile["null_cells"]),
                    ("Linhas duplicadas", profile["duplicate_rows"]),
                ):
                    if amount:
                        st.warning(f"{amount:,} {label.lower()} detectadas.".replace(",", "."))
                st.dataframe(
                    profile["column_profiles"],
                    hide_index=True,
                    width="stretch",
                )
