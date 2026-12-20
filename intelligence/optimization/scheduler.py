"""Smart Maintenance Optimizer using Google OR-Tools CP-SAT.

Optimizes maintenance task scheduling across technician shift slots while
respecting asset criticality, priority weights, duration, and capacity limits.
Always returns human-reviewable recommendations — never executes automated
equipment shutdowns or control-system changes.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

PRIORITY_WEIGHT = {"critical": 40, "high": 25, "medium": 12, "low": 5}
CRITICALITY_WEIGHT = {"critical": 20, "high": 12, "medium": 6, "low": 2}


def optimize_maintenance_schedule(
    items: list[dict[str, Any]],
    technicians: list[dict[str, Any]] | None = None,
    horizon_days: int = 5,
    hours_per_day: int = 8,
) -> dict[str, Any]:
    """Solve maintenance scheduling problem with OR-Tools CP-SAT (graceful greedy fallback)."""
    if not items:
        return {
            "solver": "none",
            "status": "empty",
            "schedule": [],
            "total_scheduled": 0,
            "utilization_pct": 0.0,
            "notes": ["No pending maintenance recommendations or tasks to schedule."],
        }

    techs = technicians or [
        {"id": "tech-1", "name": "Alex Rivera (HVAC Lead)", "skills": ["hvac", "mechanical", "controls"], "daily_hours": hours_per_day},
        {"id": "tech-2", "name": "Priya Nair (Controls & Sensors)", "skills": ["controls", "sensors", "electrical"], "daily_hours": hours_per_day},
        {"id": "tech-3", "name": "David Chen (Field Technician)", "skills": ["hvac", "filters", "mechanical"], "daily_hours": hours_per_day},
    ]

    total_slots = horizon_days
    now = datetime.now(timezone.utc).replace(hour=8, minute=0, second=0, microsecond=0)
    solver_used = "ortools_cp_sat"
    assignments: list[dict[str, Any]] = []

    try:
        from ortools.sat.python import cp_model  # type: ignore[import-not-found]

        model = cp_model.CpModel()
        x: dict[tuple[int, int, int], Any] = {}

        for i, item in enumerate(items):
            dur = max(1, int(round(float(item.get("estimated_duration_hours", 2)))))
            for t_idx in range(len(techs)):
                for d in range(total_slots):
                    x[(i, t_idx, d)] = model.NewBoolVar(f"x_{i}_{t_idx}_{d}")
            # Each task scheduled at most once
            model.Add(sum(x[(i, t_idx, d)] for t_idx in range(len(techs)) for d in range(total_slots)) <= 1)

        # Daily technician hour capacity
        for t_idx, tech in enumerate(techs):
            cap = int(tech.get("daily_hours", hours_per_day))
            for d in range(total_slots):
                model.Add(
                    sum(
                        max(1, int(round(float(items[i].get("estimated_duration_hours", 2))))) * x[(i, t_idx, d)]
                        for i in range(len(items))
                    ) <= cap
                )

        # Objective: maximize weighted priority + criticality scheduled EARLIER + small skill match bonus
        obj_terms = []
        for i, item in enumerate(items):
            base_w = PRIORITY_WEIGHT.get(str(item.get("priority", "medium")).lower(), 10)
            crit_w = CRITICALITY_WEIGHT.get(str(item.get("criticality", "medium")).lower(), 6)
            req_skills = {s.lower() for s in item.get("required_skills", [])}
            for t_idx, tech in enumerate(techs):
                t_skills = {s.lower() for s in tech.get("skills", [])}
                skill_bonus = 6 if (req_skills & t_skills) else 0
                for d in range(total_slots):
                    earliness_bonus = (total_slots - d) * 3
                    obj_terms.append((base_w + crit_w + earliness_bonus + skill_bonus) * x[(i, t_idx, d)])
        model.Maximize(sum(obj_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 3.0
        status = solver.Solve(model)
        status_name = solver.StatusName(status)

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            raise RuntimeError(f"CP-SAT returned {status_name}")

        tech_day_used: dict[tuple[int, int], float] = {}
        for i, item in enumerate(items):
            placed = False
            for t_idx, tech in enumerate(techs):
                for d in range(total_slots):
                    if solver.Value(x[(i, t_idx, d)]) == 1:
                        dur = float(item.get("estimated_duration_hours", 2))
                        offset_h = tech_day_used.get((t_idx, d), 0.0)
                        start_dt = now + timedelta(days=d + 1, hours=offset_h)
                        end_dt = start_dt + timedelta(hours=dur)
                        tech_day_used[(t_idx, d)] = offset_h + dur
                        assignments.append({
                            "id": item.get("id"),
                            "title": item.get("title"),
                            "equipment_code": item.get("equipment_code"),
                            "priority": item.get("priority", "medium"),
                            "technician_id": tech["id"],
                            "technician_name": tech["name"],
                            "day_index": d + 1,
                            "suggested_start": start_dt.isoformat(),
                            "suggested_end": end_dt.isoformat(),
                            "estimated_duration_hours": dur,
                            "approval_required": True,
                        })
                        placed = True
                        break
                if placed:
                    break
    except Exception:
        # Transparent greedy priority fallback
        solver_used = "greedy_priority_fallback"
        sorted_items = sorted(
            items,
            key=lambda it: PRIORITY_WEIGHT.get(str(it.get("priority", "medium")).lower(), 10)
            + CRITICALITY_WEIGHT.get(str(it.get("criticality", "medium")).lower(), 6),
            reverse=True,
        )
        tech_hours = {(t_idx, d): 0.0 for t_idx in range(len(techs)) for d in range(total_slots)}
        for item in sorted_items:
            dur = float(item.get("estimated_duration_hours", 2))
            placed = False
            for d in range(total_slots):
                for t_idx, tech in enumerate(techs):
                    if tech_hours[(t_idx, d)] + dur <= float(tech.get("daily_hours", hours_per_day)):
                        start_dt = now + timedelta(days=d + 1, hours=tech_hours[(t_idx, d)])
                        end_dt = start_dt + timedelta(hours=dur)
                        tech_hours[(t_idx, d)] += dur
                        assignments.append({
                            "id": item.get("id"),
                            "title": item.get("title"),
                            "equipment_code": item.get("equipment_code"),
                            "priority": item.get("priority", "medium"),
                            "technician_id": tech["id"],
                            "technician_name": tech["name"],
                            "day_index": d + 1,
                            "suggested_start": start_dt.isoformat(),
                            "suggested_end": end_dt.isoformat(),
                            "estimated_duration_hours": dur,
                            "approval_required": True,
                        })
                        placed = True
                        break
                if placed:
                    break

    total_assigned_h = sum(a["estimated_duration_hours"] for a in assignments)
    total_cap_h = sum(float(t.get("daily_hours", hours_per_day)) for t in techs) * total_slots
    return {
        "solver": solver_used,
        "status": "optimal_or_feasible",
        "horizon_days": horizon_days,
        "total_items": len(items),
        "total_scheduled": len(assignments),
        "total_hours_assigned": round(total_assigned_h, 1),
        "utilization_pct": round(100.0 * total_assigned_h / max(total_cap_h, 1.0), 1),
        "schedule": sorted(assignments, key=lambda a: (a["day_index"], a["suggested_start"])),
        "notes": [
            "Human approval is mandatory before dispatching technicians or modifying operating schedules.",
            "No automated equipment shutdowns or BMS setpoint writes are performed.",
        ],
    }
