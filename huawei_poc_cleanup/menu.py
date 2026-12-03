#!/usr/bin/env python3
"""Menu interativo de passos do kit de encerramento de PoC Huawei Cloud.

O menu apenas orquestra os auxiliares existentes (tools/*.py e cleanup.py).
Nenhuma credencial é solicitada ou gravada por ele: plan/apply/audit continuam
passando por tools/cloud_session.py, que pede Account ID, AK e SK de forma oculta.

Uso:
  python menu.py                 # menu interativo
  python menu.py --list          # lista os passos e o status registrado
  python menu.py --run 1,3-4     # executa passos não destrutivos sem menu
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "reports" / "menu_state.json"
PY = sys.executable
APPLY_PHRASE = "CONFIRMO EXCLUSAO PERMANENTE"

EXIT_MEANING = {
    0: "concluído sem pendências nas consultas executadas (não certifica custo zero)",
    1: "erro fatal de configuração, conta, plano ou execução inicial",
    2: "pendências: consultas não verificadas, recursos, assinaturas ou falhas "
       "(no auxiliar também pode ser uso inválido)",
    130: "interrompido pelo usuário",
}


class Abort(Exception):
    """Passo cancelado pelo usuário ou por pré-condição não atendida."""


# --------------------------------------------------------------------------- util
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(STATE_FILE)


def ask(prompt, default=None):
    suffix = f" [{default}]" if default is not None else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or (default or "")


def confirm(prompt, default=False):
    hint = "S/n" if default else "s/N"
    value = input(f"{prompt} ({hint}): ").strip().lower()
    if not value:
        return default
    return value in ("s", "sim", "y", "yes")


def run(cmd):
    print("\n$ " + " ".join(str(c) for c in cmd), flush=True)
    try:
        return subprocess.run([str(c) for c in cmd], cwd=ROOT, check=False).returncode
    except KeyboardInterrupt:
        return 130


def in_venv():
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


def require_file(path, hint):
    if not (ROOT / path).is_file():
        raise Abort(f"{path} não encontrado. {hint}")


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------- passos
def step_integrity():
    return run([PY, "tools/check_integrity.py"])


def step_install():
    if not in_venv():
        print("Atenção: este Python não está em um ambiente virtual (.venv).")
        print("Recomendado: crie com 'python3 -m venv .venv' e rode o menu com o Python do .venv.")
        if not confirm("Instalar mesmo assim neste Python?"):
            raise Abort("Instalação cancelada.")
    return run([PY, "-m", "pip", "install", "-r", "requirements.txt"])


def step_local_tests():
    return run([PY, "tools/check_local.py"])


def step_demo():
    return run([PY, "tools/review_report.py", "examples/report_demo.json"])


def step_config():
    modes = {
        "1": ("report", "apenas lista assinaturas (recomendado no primeiro teste)"),
        "2": ("disable_auto_renew", "cancela somente a renovação automática"),
        "3": ("unsubscribe", "cancelamento contratual completo — DESTRUTIVO"),
    }
    target = ROOT / "config.json"
    if target.is_file():
        current = json.loads(target.read_text(encoding="utf-8"))
        print(f"config.json já existe (subscription_action={current.get('subscription_action')}).")
        if not confirm("Sobrescrever a partir do exemplo?"):
            raise Abort("config.json mantido sem alterações.")
    print("Tratamento das assinaturas no apply:")
    for k, (mode, desc) in modes.items():
        print(f"  {k}) {mode:<20} {desc}")
    choice = ask("Escolha", "1")
    if choice not in modes:
        raise Abort("Opção inválida.")
    mode = modes[choice][0]
    if mode == "unsubscribe" and not confirm(
            "unsubscribe pode liberar instâncias/dados e gerar taxas. Confirmar este modo?"):
        raise Abort("Modo unsubscribe não confirmado.")
    data = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    data["subscription_action"] = mode
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(target, 0o600)
    print(f"config.json gravado com subscription_action={mode}.")
    if (ROOT / "plan.json").is_file():
        print("Aviso: o plan.json existente foi gerado com outra configuração; gere um novo plano (passo 6).")
    return 0


def step_plan():
    require_file("config.json", "Execute o passo 5 primeiro.")
    print("Somente leitura: consulta a nuvem e grava plan.json e reports/. Nenhuma exclusão é enviada.")
    print("Interrompa pipelines/integrações que criam recursos antes de continuar.")
    if not confirm("Gerar o plano agora?", True):
        raise Abort("Plano não gerado.")
    return run([PY, "tools/cloud_session.py", "plan", "--config", "config.json", "--plan", "plan.json"])


def plan_findings(plan, cfg):
    """Pré-verificações locais equivalentes às que cleanup.py fará no apply."""
    issues, warnings = [], []
    try:
        created = datetime.fromisoformat(plan["created_at"])
        age_h = (datetime.now(timezone.utc) - created).total_seconds() / 3600
        max_h = cfg.get("plan_max_age_hours", 24)
        if age_h > max_h:
            issues.append(f"plano vencido ({age_h:.1f} h > {max_h} h): gere outro plano")
        else:
            warnings.append(f"idade do plano: {age_h:.1f} h de {max_h} h permitidas")
    except (KeyError, ValueError):
        issues.append("created_at ausente ou inválido")
    try:
        sys.path.insert(0, str(ROOT))
        import cleanup  # noqa: E402  (somente para comparar versão; não acessa a nuvem)
        if plan.get("version") != cleanup.VERSION:
            issues.append(f"plano da versão {plan.get('version')}, motor {cleanup.VERSION}: gere outro plano")
    except Exception as exc:  # pragma: no cover - depende do ambiente
        warnings.append(f"não foi possível conferir a versão do motor ({type(exc).__name__})")
    if plan.get("subscription_action") != cfg.get("subscription_action"):
        issues.append("subscription_action do plano difere do config.json: gere outro plano")
    errors = plan.get("errors", [])
    if errors:
        issues.append(f"{len(errors)} consulta(s) não verificada(s): apply será recusado sem "
                      "--allow-incomplete-inventory")
        kinds = sorted({e.get("kind", "?") for e in errors})
        warnings.append("tipos não verificados: " + ", ".join(kinds[:15]) + (" ..." if len(kinds) > 15 else ""))
    return issues, warnings


def step_review_plan():
    require_file("plan.json", "Execute o passo 6 primeiro.")
    code = run([PY, "tools/review_report.py", "plan.json"])
    if code != 0:
        return code
    plan = read_json("plan.json")
    cfg = read_json("config.json") if (ROOT / "config.json").is_file() else {}
    issues, warnings = plan_findings(plan, cfg)
    print("\nPré-verificação local do plano:")
    for w in warnings:
        print("  - " + w)
    for i in issues:
        print("  ! " + i)
    resources = plan.get("resources", [])
    if resources and confirm(f"Listar os {len(resources)} alvo(s) do plano?", True):
        for r in sorted(resources, key=lambda r: (r["scope"].get("region", ""), r["kind"], r["id"])):
            print(f"  {r['scope'].get('region', ''):<18} {r['kind']:<28} {r.get('action', ''):<16} "
                  f"{r.get('name', '')} ({r['id']})")
    print("\nNão edite plan.json: o hash de integridade rejeita alterações.")
    return 2 if issues else 0


def step_apply():
    require_file("config.json", "Execute o passo 5 primeiro.")
    require_file("plan.json", "Execute os passos 6 e 7 primeiro.")
    plan = read_json("plan.json")
    cfg = read_json("config.json")
    issues, _ = plan_findings(plan, cfg)
    allow_incomplete = False
    blocking = [i for i in issues if "não verificada" not in i]
    if blocking:
        raise Abort("Plano não pode ser aplicado: " + "; ".join(blocking))
    print("=" * 72)
    print("EXCLUSÃO PERMANENTE de recursos e dados na conta PoC.")
    print(f"Alvos no plano: {len(plan.get('resources', []))} | "
          f"assinaturas: {cfg.get('subscription_action')} | não há rollback.")
    print("Use somente em conta integralmente descartável. Execute fora de uma ECS da própria conta.")
    print("=" * 72)
    if plan.get("errors"):
        print(f"O plano tem {len(plan['errors'])} consulta(s) não verificada(s).")
        allow_incomplete = confirm("Executar limpeza PARCIAL explícita (--allow-incomplete-inventory)?")
        if not allow_incomplete:
            raise Abort("Corrija permissões/endpoints e gere outro plano.")
    account = ask("Account ID da conta PoC (será confirmado de novo pelo auxiliar)")
    if not account or account != plan.get("domain_id"):
        raise Abort("Account ID vazio ou diferente do domain_id registrado no plano.")
    if ask(f'Digite exatamente "{APPLY_PHRASE}" para continuar') != APPLY_PHRASE:
        raise Abort("Frase de confirmação não confere.")
    cmd = [PY, "tools/cloud_session.py", "apply", "--config", "config.json", "--plan", "plan.json",
           "--confirm-domain", account, "--acknowledge-data-loss"]
    if allow_incomplete:
        cmd.append("--allow-incomplete-inventory")
    return run(cmd)


def step_audit():
    require_file("config.json", "Execute o passo 5 primeiro.")
    print("Somente leitura: consulta o que permaneceu na conta.")
    return run([PY, "tools/cloud_session.py", "audit", "--config", "config.json"])


def latest_report():
    reports = [p for p in (ROOT / "reports").glob("*/report.json") if not p.parent.name.startswith("offline_")]
    return max(reports, key=lambda p: p.parent.name) if reports else None


def step_last_report():
    report = latest_report()
    if not report:
        raise Abort("Nenhum reports/<execução>/report.json encontrado. Execute plan, apply ou audit.")
    print(f"Relatório mais recente: {report.relative_to(ROOT)}")
    code = run([PY, "tools/review_report.py", str(report.relative_to(ROOT))])
    data = json.loads(report.read_text(encoding="utf-8"))
    print(f"Resultado: {data.get('result')}")
    for f in data.get("execution_failures", [])[:20]:
        print(f"  ! {f.get('kind')} {f.get('id', '')} {f.get('reason', f.get('exception', ''))}")
    return code


def step_postman_guard():
    node = shutil.which("node")
    if not node:
        raise Abort("Node.js não encontrado no PATH; este passo é opcional.")
    return run([node, "postman/test_guard.cjs"])


STEPS = [
    # (número, título, acessa nuvem, destrutivo, função)
    (1, "Verificar integridade do pacote (SHA-256)", False, False, step_integrity),
    (2, "Instalar dependências (requirements.txt)", False, False, step_install),
    (3, "Testes locais + selfcheck (rede bloqueada)", False, False, step_local_tests),
    (4, "Praticar leitura com relatório fictício", False, False, step_demo),
    (5, "Criar config.json e escolher tratamento de assinaturas", False, False, step_config),
    (6, "Gerar plano — inventário somente leitura", True, False, step_plan),
    (7, "Revisar plano e pré-verificar bloqueios do apply", False, False, step_review_plan),
    (8, "EXECUTAR EXCLUSÃO (apply) — irreversível", True, True, step_apply),
    (9, "Auditoria pós-execução — somente leitura", True, False, step_audit),
    (10, "Resumir o relatório mais recente", False, False, step_last_report),
    (11, "MaaS: testar bloqueio pre-request Postman (opcional)", False, False, step_postman_guard),
]
BY_NUM = {s[0]: s for s in STEPS}


def parse_selection(text):
    """'1,3-5' -> [1, 3, 4, 5]; mantém a ordem informada e remove repetições."""
    result = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            nums = range(int(a), int(b) + 1)
        else:
            nums = [int(part)]
        for n in nums:
            if n not in BY_NUM:
                raise ValueError(f"passo inexistente: {n}")
            if n not in result:
                result.append(n)
    if not result:
        raise ValueError("nenhum passo informado")
    return result


def render_menu(state):
    lines = ["", "Huawei Cloud PoC Cleanup — passos", "-" * 72]
    for num, title, cloud, destructive, _ in STEPS:
        st = state.get(str(num), {})
        mark = {"ok": "[✓]", "falhou": "[✗]", "cancelado": "[-]"}.get(st.get("status"), "[ ]")
        tags = ("  ☁" if cloud else "") + ("  ⚠ DESTRUTIVO" if destructive else "")
        lines.append(f"{mark} {num:>2}. {title}{tags}")
    lines += ["-" * 72,
              "☁ acessa a nuvem (pede credenciais ocultas)   [✓] ok  [✗] falhou  [-] cancelado",
              "Selecione um passo (ex.: 3), vários (1,3-4), 'l' limpar status, 'q' sair."]
    return "\n".join(lines)


def execute(num, state, interactive=True):
    _, title, cloud, destructive, func = BY_NUM[num]
    print("\n" + "=" * 72 + f"\nPasso {num}: {title}\n" + "=" * 72)
    if destructive and not interactive:
        print("Passo destrutivo só pode ser executado pelo menu interativo.")
        code, status = 2, "cancelado"
    else:
        try:
            code = func()
            status = "ok" if code == 0 else "falhou"
        except Abort as exc:
            print(f"Cancelado: {exc}")
            code, status = None, "cancelado"
        except KeyboardInterrupt:
            print("\nInterrompido.")
            code, status = 130, "cancelado"
    if code is not None:
        meaning = (EXIT_MEANING.get(code, "consulte a saída acima") if cloud
                   else {0: "sucesso", 130: EXIT_MEANING[130]}.get(code, "falhou; consulte a saída acima"))
        print(f"\nCódigo de saída {code}: {meaning}")
    state[str(num)] = {"status": status, "exit_code": code, "time": now()}
    save_state(state)
    return status == "ok"


def interactive():
    if not in_venv():
        print("Aviso: o menu não está rodando dentro de um ambiente virtual (.venv).")
    while True:
        state = load_state()
        print(render_menu(state))
        try:
            choice = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice in ("q", "0", "sair"):
            return 0
        if choice == "l":
            save_state({})
            continue
        try:
            selection = parse_selection(choice)
        except ValueError as exc:
            print(f"Seleção inválida: {exc}")
            continue
        for i, num in enumerate(selection):
            ok = execute(num, state)
            if not ok and i + 1 < len(selection):
                print("Sequência interrompida: corrija este passo antes de seguir.")
                break
            if i + 1 < len(selection):
                input("\nPasso concluído. Enter para o próximo passo...")
        input("\nEnter para voltar ao menu...")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="lista os passos e o status registrado")
    parser.add_argument("--run", metavar="PASSOS", help="executa passos não destrutivos, ex.: 1,3-4")
    args = parser.parse_args(argv)
    if args.list:
        print(render_menu(load_state()))
        return 0
    if args.run:
        try:
            selection = parse_selection(args.run)
        except ValueError as exc:
            parser.error(str(exc))
        state = load_state()
        for num in selection:
            if not execute(num, state, interactive=False):
                return 2
        return 0
    return interactive()


if __name__ == "__main__":
    sys.exit(main())
