"""Four shapes, one function signature."""

from lab8.shapes import orchestrator, single, swarm_reference, workflow
from bonus.anti_fraud import run_claim as anti_fraud_run_claim

SHAPES = {
    "workflow": workflow.run_claim,
    "single": single.run_claim,
    "orchestrator": orchestrator.run_claim,
    "swarm": swarm_reference.run_claim,
    "anti_fraud": anti_fraud_run_claim,
}
