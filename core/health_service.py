import math
import sqlite3
from statistics import fmean
from typing import Any

from core.evidence_service import read_evidence
from core.history_service import HistoryService
from core.manifest_generator import ManifestGenerator
from core.manifest_loader import load_manifest
from core.settings import BASE_DIR, DATABASE_PATH, MANIFESTS_DIR


class HealthService:

    @staticmethod
    def project_metrics(
        projects: list[Any],
        history: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Aggregate project metrics from persisted execution history/evidence."""
        executions = (
            HistoryService.get_history(limit=None) if history is None else history
        )
        aggregated: dict[str, dict[str, Any]] = {}

        def value(record: Any, key: str, default: Any = None) -> Any:
            if isinstance(record, dict):
                return record.get(key, default)
            return getattr(record, key, default)

        def empty_metrics(project_id: str, project_name: str) -> dict[str, Any]:
            return {
                "project_id": project_id,
                "project_name": project_name,
                "executions_total": 0,
                "successful_executions": 0,
                "failed_executions": 0,
                "durations": [],
                "quality_scores": [],
                "approvals": 0,
                "rejections": 0,
                "reviews": 0,
                "inputs_processed": 0,
                "outputs_generated": 0,
                "latest_execution": None,
            }

        for project in projects:
            project_id = value(project, "id")
            if isinstance(project_id, str) and project_id:
                project_name = value(project, "name", project_id)
                aggregated[project_id] = empty_metrics(
                    project_id,
                    str(project_name or project_id),
                )

        for execution in executions:
            project_id = value(execution, "project_id")
            if not isinstance(project_id, str) or not project_id:
                continue
            metrics = aggregated.setdefault(
                project_id,
                empty_metrics(
                    project_id,
                    str(value(execution, "project_name", project_id) or project_id),
                ),
            )
            metrics["executions_total"] += 1
            status = str(value(execution, "status", "")).lower()
            if status == "success":
                metrics["successful_executions"] += 1
            elif status in {"failed", "error"}:
                metrics["failed_executions"] += 1

            duration = value(execution, "duration_seconds")
            if (
                isinstance(duration, (int, float))
                and not isinstance(duration, bool)
                and math.isfinite(duration)
                and duration >= 0
            ):
                metrics["durations"].append(float(duration))

            execution_id = value(execution, "execution_id")
            evidence = (
                read_evidence(execution_id)
                if isinstance(execution_id, str) and execution_id
                else None
            )
            if evidence is not None:
                quality = evidence.get("quality")
                score = quality.get("score") if isinstance(quality, dict) else None
                if (
                    isinstance(score, (int, float))
                    and not isinstance(score, bool)
                    and math.isfinite(score)
                ):
                    metrics["quality_scores"].append(float(score))
                certificate_status = evidence.get("certificate_status")
                status_counter = {
                    "approved": "approvals",
                    "rejected": "rejections",
                    "review": "reviews",
                }.get(certificate_status) if isinstance(certificate_status, str) else None
                if status_counter:
                    metrics[status_counter] += 1

            if evidence is not None:
                input_files = evidence.get("inputs", [])
                output_files = evidence.get("outputs", [])
            else:
                input_files = value(execution, "uploaded_files", [])
                output_files = value(execution, "outputs", [])
            metrics["inputs_processed"] += (
                len(input_files) if isinstance(input_files, list) else 0
            )
            metrics["outputs_generated"] += (
                len(output_files) if isinstance(output_files, list) else 0
            )

            if metrics["latest_execution"] is None:
                metrics["latest_execution"] = {
                    "execution_id": execution_id,
                    "status": value(execution, "status"),
                    "timestamp": (
                        value(execution, "finished_at")
                        or value(execution, "end_time")
                        or value(execution, "started_at")
                        or value(execution, "start_time")
                    ),
                }

        results = []
        for metrics in aggregated.values():
            durations = metrics.pop("durations")
            scores = metrics.pop("quality_scores")
            total = metrics["executions_total"]
            metrics.update(
                {
                    "success_rate": (
                        metrics["successful_executions"] / total * 100
                        if total
                        else None
                    ),
                    "average_duration_seconds": fmean(durations) if durations else None,
                    "minimum_duration_seconds": min(durations) if durations else None,
                    "maximum_duration_seconds": max(durations) if durations else None,
                    "average_quality_score": fmean(scores) if scores else None,
                    "last_quality_score": scores[0] if scores else None,
                }
            )
            results.append(metrics)

        return sorted(
            results,
            key=lambda item: (item["project_name"].casefold(), item["project_id"]),
        )

    @staticmethod
    def diagnose() -> dict[str, Any]:
        manifests = ManifestGenerator.list_manifest_files()
        details = []
        valid_count = 0

        for manifest_path in manifests:
            item: dict[str, Any] = {
                "id": manifest_path.stem,
                "valid": False,
                "project_path": False,
                "entrypoint": False,
                "outputs": False,
                "outputs_configured": False,
                "healthy": False,
                "error": None,
            }
            try:
                manifest = ManifestGenerator.validate_yaml(
                    ManifestGenerator.read_manifest_yaml(manifest_path)
                )
                item["valid"] = True
                project_path = (BASE_DIR / manifest.project_path).resolve()
                item["project_path"] = project_path.is_dir()
                item["entrypoint"] = manifest.runtime == "declarative" or (project_path / manifest.entrypoint.script).is_file()
                item["outputs_configured"] = bool(manifest.outputs) and all(
                    output.strip() for output in manifest.outputs
                )
                output_folder = project_path / getattr(
                    manifest,
                    "output_folder",
                    "data/output",
                )
                if getattr(manifest, "result_protocol", None) == "python_return_paths_v1":
                    from core.orchestrator import Orchestrator
                    output_folder = Orchestrator.get_project_output_folder(manifest)
                item["outputs"] = all(
                    (output_folder / output).exists()
                    for output in manifest.outputs
                ) and bool(manifest.outputs)
                item["healthy"] = all(
                    (
                        item["valid"],
                        item["project_path"],
                        item["entrypoint"],
                        item["outputs_configured"],
                    )
                )
                valid_count += 1
            except Exception as error:
                item["error"] = str(error)
            details.append(item)

        healthy_count = sum(item["healthy"] for item in details)
        return {
            "manifest_count": len(manifests),
            "valid_manifests": valid_count,
            "healthy_projects": healthy_count,
            "unhealthy_projects": len(manifests) - healthy_count,
            "outputs_configured": sum(item["outputs_configured"] for item in details),
            "projects_found": sum(item["project_path"] for item in details),
            "valid_paths": sum(item["project_path"] for item in details),
            "entrypoints_found": sum(item["entrypoint"] for item in details),
            "accessible_outputs": sum(item["outputs"] for item in details),
            "details": details,
        }

    @staticmethod
    def diagnose_details() -> dict[str, Any]:
        python_ok = True
        python_version = "unknown"
        try:
            import sys
            python_version = sys.version.split()[0]
        except Exception:
            python_ok = False

        manifests = ManifestGenerator.list_manifest_files()
        manifest_status = {
            "count": len(manifests),
            "valid": 0,
            "invalid": 0,
            "healthy_projects": 0,
            "projects_needing_attention": 0,
            "items": [],
        }

        for manifest_path in manifests:
            item = {
                "id": manifest_path.stem,
                "path": str(manifest_path),
                "valid": False,
                "error": None,
            }
            try:
                load_manifest(manifest_path.stem)
                item["valid"] = True
                manifest_status["valid"] += 1
            except Exception as error:
                item["error"] = str(error)
                manifest_status["invalid"] += 1
            manifest_status["items"].append(item)

        sqlite_ok = False
        sqlite_errors = None
        try:
            sqlite_ok = DATABASE_PATH.parent.exists()
            with sqlite3.connect(DATABASE_PATH) as connection:
                connection.execute("SELECT 1").fetchone()
            sqlite_ok = True
        except Exception as error:
            sqlite_errors = str(error)

        problems = []
        healthy_project_count = 0
        external_projects = []
        for manifest_path in manifests:
            try:
                manifest = load_manifest(manifest_path.stem)
                project_dir = (BASE_DIR / manifest.project_path).resolve()
                project_exists = project_dir.is_dir()
                entrypoint_exists = manifest.runtime == "declarative" or (
                    project_dir / manifest.entrypoint.script
                ).is_file()
                outputs_configured = bool(manifest.outputs) and all(
                    output.strip() for output in manifest.outputs
                )
                healthy = (
                    project_exists
                    and entrypoint_exists
                    and outputs_configured
                )
                if healthy:
                    healthy_project_count += 1
                if not project_exists:
                    problems.append(f"project_path_missing:{manifest.id}")
                if project_exists and not entrypoint_exists:
                    problems.append(f"entrypoint_missing:{manifest.id}")
                if not outputs_configured:
                    problems.append(f"outputs_not_configured:{manifest.id}")
                external_projects.append({
                    "id": manifest.id,
                    "path": str(project_dir),
                    "exists": project_exists,
                    "entrypoint_exists": entrypoint_exists,
                    "outputs_configured": outputs_configured,
                    "healthy": healthy,
                    "output_folder": str(project_dir / getattr(manifest, "output_folder", "data/output")),
                })
            except Exception as error:
                problems.append(f"project_manifest_invalid:{manifest_path.stem}")
                external_projects.append({
                    "id": manifest_path.stem,
                    "path": str(manifest_path),
                    "exists": False,
                    "entrypoint_exists": False,
                    "outputs_configured": False,
                    "healthy": False,
                    "output_folder": None,
                    "error": str(error),
                })
        manifest_status["healthy_projects"] = healthy_project_count
        manifest_status["projects_needing_attention"] = (
            len(manifests) - healthy_project_count
        )

        output_status = []
        for manifest_path in manifests:
            try:
                manifest = load_manifest(manifest_path.stem)
                project_dir = (BASE_DIR / manifest.project_path).resolve()
                output_dir = project_dir / getattr(manifest, "output_folder", "data/output")
                if getattr(manifest, "result_protocol", None) == "python_return_paths_v1":
                    from core.orchestrator import Orchestrator
                    output_dir = Orchestrator.get_project_output_folder(manifest)
                generated_outputs = [
                    output
                    for output in manifest.outputs
                    if (output_dir / output).is_file()
                ]
                output_status.append({
                    "project_id": manifest.id,
                    "output_dir": str(output_dir),
                    "exists": output_dir.exists(),
                    "configured": bool(manifest.outputs),
                    "generated": generated_outputs,
                    "missing": [
                        output
                        for output in manifest.outputs
                        if output not in generated_outputs
                    ],
                    "files": [p.name for p in output_dir.glob("*") if p.is_file()] if output_dir.exists() else [],
                })
            except Exception as error:
                output_status.append({
                    "project_id": manifest_path.stem,
                    "output_dir": None,
                    "exists": False,
                    "configured": False,
                    "generated": [],
                    "missing": [],
                    "files": [],
                    "error": str(error),
                })

        permissions = []
        for path in [BASE_DIR, MANIFESTS_DIR, DATABASE_PATH.parent, BASE_DIR / "inputs"]:
            try:
                permissions.append({
                    "path": str(path),
                    "exists": path.exists(),
                    "writable": path.exists() and (path.stat().st_mode & 0o200) != 0,
                })
            except Exception as error:
                permissions.append({
                    "path": str(path),
                    "exists": False,
                    "writable": False,
                    "error": str(error),
                })

        if not python_ok:
            problems.append("python_unavailable")
        if manifest_status["invalid"]:
            problems.append("invalid_manifest")
        if not sqlite_ok:
            problems.append("sqlite_unavailable")

        critical_problems = {
            "python_unavailable",
            "invalid_manifest",
            "sqlite_unavailable",
        }
        status = (
            "error"
            if any(problem in critical_problems for problem in problems)
            else "warning"
            if problems
            else "ok"
        )

        return {
            "status": status,
            "python": {
                "ok": python_ok,
                "version": python_version,
            },
            "manifests": manifest_status,
            "sqlite": {
                "ok": sqlite_ok,
                "path": str(DATABASE_PATH),
                "error": sqlite_errors,
            },
            "projects": external_projects,
            "outputs": output_status,
            "permissions": permissions,
            "problems": problems,
        }
