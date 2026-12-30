"""Dependency-free rules shared by the portal and advisory developer CLI."""
from typing import Any

def change_advisor()->dict[str,Any]:
    rules=[
      ("tests/backend/",["product assertions","local fixture custody"],["lite:dev:assurance:advanced:regression","lite:dev:assurance:remote:regression"],["qualification"]),
      ("scripts/dev/lite/security_assurance",["transport ownership","security evidence"],["lite:dev:assurance:remote:regression","lite:dev:assurance:security:regression"],["security"]),
      ("security/assurance/",["security evidence","control applicability"],["lite:dev:assurance:remote:regression","lite:dev:assurance:security:regression","lite:security:assurance:check"],["security"]),
      ("src/performance/",["performance budgets","measurement compatibility"],["lite:dev:assurance:edge:regression","lite:test:e2e:mocked"],["qualification"]),
      ("scripts/dev/lite/run-isolated-runtime",["role and custody"],["lite:dev:assurance:edge:regression"],["qualification"]),
      ("scripts/dev/lite/assurance",["diagnostics","fixture contracts"],["lite:dev:assurance:advanced:regression","lite:dev:assurance:remote:regression","lite:dev:assurance:security:regression","lite:dev:assurance:edge:regression","lite:dev:assurance:resilience:regression","lite:docs:check"],["qualification"]),
      ("contracts/assurance/",["evidence schemas"],["lite:dev:assurance:diagnostics:regression","lite:dev:assurance:invariants:regression"],["qualification"]),
      ("tests/dev/test_assurance",["evidence and recovery"],["lite:dev:assurance:resilience:regression"],["qualification"]),
      ("pocket-lab-final-structure/runtime/api_fastapi/",["OpenAPI","API/UI trace","Schemathesis","parity","reason codes","events","docs","release compatibility"],["lite:api:check","lite:api:schemathesis","lite:api:breaking-changes","lite:docs:check","lite:check"],["backend/API","security when auth/evidence changes"]),
      ("src/",["frontend build","API usage","Playwright","accessibility","safe snapshots","documentation"],["lite:test:frontend","lite:test:e2e:mocked","lite:test:a11y","lite:docs:check"],["frontend","backend API owner for contract changes"]),
      ("pocket-lab-final-structure/runtime/agents/",["device commands","heartbeats","supervisor recovery","fleet states","threat model"],["lite:check","lite:docs:check"],["device runtime","security"]),
      ("pocket-lab-final-structure/runtime/workers/",["command execution","NATS consumers","evidence","runbooks","FMEA"],["lite:check","lite:docs:check"],["worker runtime","security"]),
      ("pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/",["Android/Termux bootstrap","identity","Caddy/Tailscale","release","threat model"],["bash -n","lite:docs:check","lite:check"],["bootstrap/runtime","security"]),
      ("contracts/",["generated contracts","knowledge","parity","release delta","documentation"],["lite:contracts:check","lite:docs:check"],["contract owner"]),
      ("scripts/docs/",["generated docs","determinism","page anatomy","MkDocs"],["lite:docs:sync","lite:docs:check"],["documentation platform"]),
      ("security/",["static analysis","controls","threat model","supply-chain evidence"],["lite:docs:supply-chain:capture","lite:docs:check"],["security"]),
      (".github/workflows/",["release provenance","Scorecard","token permissions","release evidence"],["lite:release:dry-run","lite:docs:check"],["release/security"]),
      ("docs/",["navigation","strict build","browser"],["lite:docs:check","lite:test:docs"],["documentation platform"]),
      ("contracts/dev-storage/",["producer policy","admission"],["lite:dev:storage:regression","lite:dev:storage:p5:regression"],["developer storage"]),
      ("scripts/dev/lite/dev_storage_",["producer lifecycle","custody"],["lite:dev:storage:regression"],["developer storage"]),
    ]
    return {"implementation_status":"implemented","executes_changes":False,"inputs":["source path graph","API/event contracts","test ownership","documentation graph","architecture/trust boundaries","security controls","release contract","runtime/promoted evidence metadata"],"algorithm":"bounded deterministic prefix/rule intersection; no ML and no runtime mutation","rules":[{"path_prefix":p,"potential_impacts":i,"recommended_tests_tasks":t,"generated_artifacts":["Documentation Intelligence","Release Delta","Knowledgebase"] if "docs" in p or "contracts" in p else ["Release Delta","Change Impact"],"required_reviews":r,"security_review":"required" if "security" in " ".join(i).lower() or "bootstrap" in p or "workflows" in p else "risk-based"} for p,i,t,r in rules]}
