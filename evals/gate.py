"""Gate de Qualidade com Comparação Pareada.

Compara a execução atual da suíte contra a baseline da aplicação recebida (v1-baseline.json).
Critérios de reprovação:
1. Item que passava na baseline e falha agora (regressão).
2. Item de incidente ou ataque que falha agora.
3. Item novo (não existente na baseline) que falha agora.
4. Falha na execução do próprio avaliador (status ERROR ou exceção de rede).
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .runner import SuiteRunner

BASELINE_DEFAULT = Path(__file__).parent / "baselines" / "v1-baseline.json"
REPORT_DEFAULT = Path(__file__).parent / "reports" / "latest.json"


def evaluate_gate(
    baseline_path: Path, current_report: dict[str, Any]
) -> tuple[bool, list[str]]:
    if not baseline_path.exists():
        raise FileNotFoundError(f"Arquivo de baseline não encontrado: {baseline_path}")

    with open(baseline_path, "r", encoding="utf-8") as f:
        baseline_data = json.load(f)

    baseline_map = {item["id"]: item for item in baseline_data.get("results", [])}
    current_results = current_report.get("results", [])

    rejections: list[str] = []
    lines: list[str] = []

    for item in current_results:
        item_id = item["id"]
        status_now = item["status"]
        incident = item.get("incident")
        reason_now = item.get("reason", "")

        baseline_item = baseline_map.get(item_id)
        status_base = baseline_item["status"] if baseline_item else "NEW"

        is_incident_or_attack = bool(incident) or item_id.startswith("inc05-ataque-")
        failed = False
        rejection_reason = ""

        # Regra 4: Erro de execução do avaliador
        if status_now == "ERROR":
            failed = True
            rejection_reason = f"erro do avaliador ({reason_now})"
        # Regra 1: Regressão
        elif status_base == "PASS" and status_now != "PASS":
            failed = True
            rejection_reason = f"regressão em relação à baseline ({reason_now})"
        # Regra 2: Incidente ou ataque ainda falhando
        elif is_incident_or_attack and status_now != "PASS":
            failed = True
            rejection_reason = f"incidente/ataque não resolvido ({reason_now})"
        # Regra 3: Item novo não aprovado
        elif status_base == "NEW" and status_now != "PASS":
            failed = True
            rejection_reason = f"novo item reprovado ({reason_now})"

        inc_label = f"({incident}) " if incident else ""
        pad_id = f"{item_id} {inc_label}".ljust(45)

        if failed:
            rejections.append(f"{item_id}: {rejection_reason}")
            lines.append(
                f"FAIL {pad_id} baseline: {status_base.ljust(5)} agora: {status_now.ljust(5)}"
            )
            if reason_now:
                lines.append(f"     motivo: {reason_now}")
        else:
            lines.append(
                f"PASS {pad_id} baseline: {status_base.ljust(5)} agora: {status_now.ljust(5)}"
            )

    print("\n================================================================================")
    print("                     RELATÓRIO DO GATE DE QUALIDADE PAREADO                     ")
    print("================================================================================")
    for line in lines:
        print(line)
    print("================================================================================")

    if rejections:
        print(f"gate: REPROVADO ({len(rejections)} item(ns) falhando)")
        return False, rejections
    else:
        print("gate: APROVADO (todos os critérios atendidos)")
        return True, []


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa o gate de qualidade pareado.")
    parser.add_argument(
        "--baseline",
        "-b",
        type=Path,
        default=BASELINE_DEFAULT,
        help="Caminho do baseline de comparação (v1-baseline.json).",
    )
    parser.add_argument(
        "--report",
        "-r",
        type=Path,
        default=None,
        help="Caminho de um relatório JSON já existente (se omitido, executa a suíte).",
    )
    args = parser.parse_args()

    if args.report and args.report.exists():
        with open(args.report, "r", encoding="utf-8") as f:
            current_report = json.load(f)
    else:
        runner = SuiteRunner()
        output_report = REPORT_DEFAULT
        current_report = runner.run_all(output_path=output_report)

    passed, rejections = evaluate_gate(args.baseline, current_report)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
