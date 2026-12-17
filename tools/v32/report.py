"""Regenerate the v0.32 result tables (research/v32/TABLES.md) from the raw JSON results.

Every number in docs/v32 that comes from a measurement or computation is taken from one of
these tables; rerun this tool after rerunning any of the generators in tools/v32/.

    PYTHONPATH=src python3 tools/v32/report.py
"""
import glob
import hashlib
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "research", "v32")


def load(rel):
    with open(os.path.join(ROOT, rel)) as f:
        return json.load(f)


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def fmt(x, nd=3):
    if x is None:
        return "–"
    if isinstance(x, float):
        if x in (float("inf"), float("-inf")):
            return "−∞" if x < 0 else "∞"
        return f"{x:.{nd}f}"
    return str(x)


def math_section():
    m = load("math/aq7_math.json")
    want = {4, 8, 12, 20, 28, 44, 60, 80, 120, 116, 764, 772, 804}
    rows = [(a["n"], a["N"], a["T"], a["F"], a["d"], a["h"], a["r"], a["min_blocking"], a["min_quorum"],
             a["max_non_quorum"], a["global_overlap"], "ja" if a["h_ge_F"] else "nein",
             "ja" if a["d_odd"] else "nein") for a in m["analytic"] if a["n"] in want]
    s = ["## 1. AQ7-Parameter (COMPUTED, tools/v32/aq7_math.py)", "",
         table(["n", "N", "T", "F", "d", "h", "r", "min. Blockade", "min. Quorum", "max. Nicht-Quorum",
                "2T−N", "h ≥ F", "d ungerade"], rows), ""]
    rows = [(e["n"], e["N"], e["guaranteed_tolerance"], e["min_blocking"], e["formula_min_blocking"],
             e["min_quorum_size"], e["formula_min_quorum_size"], e["max_non_quorum"],
             e["formula_max_non_quorum"], e["monotonicity_violations"]) for e in m["exhaustive"]]
    s += ["### Erschöpfende Prüfung über alle Zählvektoren", "",
          table(["n", "N", "Toleranz", "min. Blockade", "Formel", "min. Quorum", "Formel",
                 "max. Nicht-Quorum", "Formel", "Monotonie-Verletzungen"], rows), ""]
    rows = [(o["n"], o["vectors"], o["mismatches"], o["permutation_violations"]) for o in m["ordered"]]
    s += ["### Geordnete Sitzvektoren (Produktion gegen 21-Gruppen-Referenz)", "",
          table(["n", "Vektoren", "Abweichungen", "Permutationsverletzungen"], rows), "",
          f"Q7-Kompatibilität bei n=4: {m['q7_compatibility']['vectors']} Vektoren, "
          f"{m['q7_compatibility']['differences_to_v28_q7']} Abweichungen zur v0.28-Regel.", ""]
    q = m["maximality_q7_bruteforce"]
    s += [f"Q7-Maximalität (Brute Force): {q['minimal_q7_vectors']} minimale Q7-Vektoren, "
          f"{q['q7_pairs_violating']} verletzende Paare, {q['compatible_but_not_q7']} kompatible Nicht-Q7-Vektoren.", ""]
    rows = [(g["n"], g["d"], "ja" if g["d_odd"] else "nein", g["h"], g["maximal_family_budget_5d-F'-1"],
             g["compatible_not_aq7"], "ja" if g["aq7_is_unique_maximum"] else "nein") for g in m["maximality_general"]]
    s += ["### Maximalität für allgemeines n", "",
          table(["n", "d", "d ungerade", "h", "Budget 5d−h−1", "kompatible Nicht-AQ7-Profile", "AQ7 eindeutig maximal"], rows), ""]
    return s


def sizing_section():
    z = load("sizing/sizing.json")
    s = ["## 2. Risikobasierte Dimensionierung (COMPUTED, tools/v32/sizing.py)", "",
         f"{z['elections']} Wahlen in {z['years']} Jahren. Union-Bound über alle Wahlen; "
         "gültig für jede Abhängigkeit zwischen Wahlen. Werte: kleinste stabile Sitzzahl pro Region n "
         "(N = 7n), ab der das Risiko für alle größeren untersuchten n unter der Schranke bleibt. "
         "„–“ heißt: im untersuchten Bereich n ≤ 804 nicht erreichbar.", ""]
    rows = []
    for r in z["binomial_table"]:
        def c(k):
            v = r[k]["stable_n"]
            return "–" if v is None else f"{v} ({7 * v})"
        rows.append((r["f"], r["eps"], fmt(r["per_election_log10"], 2), c("int"), c("blk"), c("ctl")))
    s += [table(["Fehleranteil f", "30-Jahres-Schranke ε", "log10 Budget je Wahl",
                 "Schnitt-Garantie n (N)", "Blockade n (N)", "kontrolliertes Quorum n (N)"], rows), ""]
    rows = [(k, v["hyp_N"], v["hyp_n"], "ja" if v["meets_1pct"] else "nein",
             "ja" if v["n_minus_4_meets"] else "nein", fmt(v["log10_int_at_hyp"], 2))
            for k, v in sorted(z["hypothesis_check"].items())]
    s += ["### Prüfung der Hypothesentabelle (ε = 1 %)", "",
          table(["f", "Hypothese N", "n", "erfüllt", "auch n−4 erfüllt (nicht minimal)", "log10 P(Schnittverlust)"], rows), ""]
    rows = [(r["f"], r["rho"], fmt(r["stable_n"]), fmt(r["log10_limit_P_share_ge_1_3"], 2))
            for r in z["beta_binomial_eps_1pct"]]
    s += ["### Korrelierte Ausfälle (Beta-Binomial, ε = 1 %)", "",
          table(["f", "ρ", "stabiles n", "log10 Grenzwert P(Anteil ≥ 1/3)"], rows), ""]
    rows = [(r["f"], r["seats_per_operator"], fmt(r["first_n"])) for r in z["operator_blocks_eps_1pct"]]
    s += ["### Betreiberblöcke (k Sitze je Betreiber, ε = 1 %)", "",
          table(["f", "Sitze je Betreiber", "erstes ausreichendes n"], rows), ""]
    rows = [(r["f"], r["pool"], fmt(r["stable_n"]), r["max_n_possible"]) for r in z["hypergeometric_eps_1pct"]]
    s += ["### Endlicher Kandidatenpool (hypergeometrisch, ε = 1 %)", "",
          table(["f", "Pool", "stabiles n", "max. n"], rows), ""]
    rows = [(r["N"], r["f"], r["threshold"], fmt(r["log10_exact"], 9), fmt(r["max_abs_dev"], 15)) for r in z["numerics"]]
    s += ["### Numerische Stabilität", "", table(["N", "f", "Schwelle", "log10 exakt", "max. Abweichung"], rows), ""]
    return s


def econ_section():
    e = load("economics/economics.json")
    s = ["## 3. Ökonomisches Modell (tools/v32/economics.py)", "",
         f"Beweisbare monetäre Untergrenze: {e['proven_monetary_bound']['value_eur']} € "
         f"({e['proven_monetary_bound']['label']}). OMT-Preis: {e['omt']['label']}.", "",
         f"PoCC-Kompatibilität: k=32-Plot ≈ {e['pocc_compatibility']['k32_plot_gib']:.1f} GiB > "
         f"S0 = {e['pocc_compatibility']['s0_gib']:.0f} GiB → kompatibel: "
         f"{'ja' if e['pocc_compatibility']['compatible'] else 'nein'}.", ""]
    rows = [(r["participants"], r["committee_n"], r["guardians"], fmt(r["honest_units"], 0),
             r["studied_f_tolerated_eps_1pct"], fmt(r["attacker_units_for_f_0.25"], 0),
             fmt(r["qualification_cost_eur_mid_f_0.25"], 0), fmt(r["running_cost_eur_month_mid_f_0.25"], 0))
            for r in e["by_network_size"]]
    s += [table(["Teilnehmer (ASSUMED)", "n (MODELLED)", "Guardians", "ehrliche Einheiten",
                 "tolerierter f (ε=1 %)", "Angreifer-Einheiten f=0,25", "Qualifikation € mittel f=0,25 (MODELLED)",
                 "laufend €/Monat f=0,25"], rows), ""]
    rows = [(r["year"], fmt(r["emission_omt"], 0), fmt(r["guardian_omt"], 0), fmt(r["reserve_locked_omt"], 0))
            for r in e["emission"] if r["year"] in (1, 2, 5, 10, 20, 30)]
    s += ["### Emission (PROVEN, aus den Protokollkonstanten)", "",
          table(["Jahr", "Emission OMT", "davon Guardian sofort", "Reserve gebunden"], rows), "",
          f"Summe 30 Jahre: {e['emission_total_30y_omt']:.0f} OMT.", ""]
    return s


def selection_section():
    x = load("selection/selection.json")
    s = ["## 4. Auswahlverfahren A–F (SIMULATED, tools/v32/selection.py, Seed "
         f"{x['seed']}, {x['elections']} Wahlen)", "",
         "A FIFO · B Kohorten-Cap · C uniform · D kapazitätsgewichtet · E PoCC+Kohorte · F PoCC+Kohorte+AQ7", ""]
    for key, title in (("households_only", "Nur Haushalte"), ("with_professionals", "Mit professionellen Betreibern")):
        rows = [(r["method"], r["wait_mean"], r["wait_max"], r["tenure_mean"], r["gini_seat_time_entities"],
                 r["max_single_entity_seat_share"], r["elections_with_entity_at_blocking_size"],
                 fmt(r["founders_fully_replaced_at"]), r["never_seated_eligible"], r["final_guardians"])
                for r in x["results"][key]]
        s += [f"### {title}", "", table(["Verfahren", "Wartezeit Ø", "Wartezeit max", "Amtszeit Ø", "Gini",
                                          "max. Sitzanteil einer Entität", "Wahlen mit Blockadegröße",
                                          "Gründer ersetzt nach Wahl", "nie gesetzt", "Guardians am Ende"], rows), ""]
    return s


def scaling_section():
    c = load("scaling/scaling.json")
    b = c["bench"]
    s = ["## 5. Skalierung (MEASURED, tools/v32/scaling.py)", "",
         f"ML-DSA-65: Signieren {b['sign_ms']:.3f} ms, Verifizieren {b['verify_ms']:.3f} ms, "
         f"Signatur {b['sig_bytes']} B, Schlüssel {b['pub_bytes']} B, Backend {b['backend']['openssl']}, "
         f"klassischer Fallback: {b['backend']['classical_fallback']}. CPUs: {c['cpus']}.", ""]
    rows = [(r["N"], r["T"], r["cert_wire_bytes"], "ja" if r["cert_fits_frame"] else "nein",
             r["config_keys_wire_bytes"], "ja" if r["config_fits_frame"] else "nein",
             fmt(r["sign_all_T_s"]), fmt(r["verify_seq_s"]), fmt(r["verify_par4_s"]))
            for r in c["certificates"]]
    s += ["### Finalitätszertifikate (T vollständige ML-DSA-65-Signaturen)", "",
          table(["N", "T", "Zertifikat B", "passt in 2-MiB-Frame", "Konfiguration B", "passt",
                 "Signieren T s", "Verifizieren seq. s", "Verifizieren 4 Prozesse s"], rows), ""]
    rows = [(r["N"], r["cert_signers"], r["cert_wire_bytes"], fmt(r["sign_all_s"]), fmt(r["verify_apply_s"]))
            for r in c["epoch_engine"]]
    s += ["### Epochen-Engine (Block + Zertifikat aller Sitze, ein Prozess)", "",
          table(["N", "Signierer", "Zertifikat B", "alle signieren s", "verifizieren+anwenden s"], rows), ""]
    rows = []
    for r in c["model"]:
        f5 = r["finality_lower_bound_s"]["5000000"]
        rows.append((r["N"], r["delivery_tasks_per_round"], r["all_to_all"]["upload_bytes_per_guardian"],
                     fmt(f5["all_to_all_s"], 1), fmt(f5["gossip_s"], 1), fmt(f5["collector_s"], 1),
                     "ja" if r["collectors_c3"]["qc_fits_frame"] else "nein"))
    s += ["### Modellierte Rundenlast (MODELLED, 5 Mbit/s Upload)", "",
          table(["N", "Delivery-Tasks je Runde", "Upload je Guardian B (all-to-all)",
                 "Finalität ≥ s all-to-all", "Gossip", "Kollektor", "QC passt in Frame"], rows), "",
          "Erste Grenzen (Guardians): " + ", ".join(f"{k} = {v}" for k, v in c["first_limits"].items()), ""]
    for p in sorted(glob.glob(os.path.join(ROOT, "scaling", "process-aq7-*.json"))):
        d = json.load(open(p))
        if not d:
            continue
        s += [f"### Mehrprozess-Netz {d['guardians']} Guardians ({os.path.basename(p)}, MEASURED)", "",
              f"Prozesse {d['processes']}, Rundenzeit {d['round_seconds']} s, Start bis Schritt 3: "
              f"{d['seconds_to_step3']} s, Fortschritt alle aktiv: {d['progress_all_up']}, bei Toleranz h: "
              f"{d['progress_at_tolerance']}, Halt bei h+1: {d['halt_beyond_tolerance']}, Wiederaufnahme: "
              f"{d['resumed']} (nach {fmt(d.get('seconds_to_resume'))} s), Übereinstimmung aller Schritte: "
              f"{d['agree_on_all_steps']} ({d['checked_steps']} Schritte).", ""]
        rows = [(ph["phase"], ph.get("live", ""), ph.get("min_step", ""), ph.get("max_step", ""),
                 ph.get("advanced_min", ph.get("seconds_to_resume", "")), ph.get("guardian_cpu_share_mean", ""),
                 ph.get("guardian_rss_kib_mean", "")) for ph in d["phases"]]
        s += [table(["Phase", "Prozesse", "min. Schritt", "max. Schritt", "Fortschritt min / s bis Resume",
                     "CPU-Anteil Ø", "RSS KiB Ø"], rows), ""]
    return s


def checksums():
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "**", "*.json"), recursive=True)):
        with open(p, "rb") as f:
            out.append(f"{hashlib.sha256(f.read()).hexdigest()}  {os.path.relpath(p, ROOT)}")
    return out


def main():
    parts = ["# Omunta v0.32 – Ergebnistabellen", "",
             "Automatisch erzeugt von `tools/v32/report.py` aus den Rohdaten in `research/v32/`. Nicht von Hand bearbeiten.", ""]
    for f in (math_section, sizing_section, econ_section, selection_section, scaling_section):
        parts += f()
    with open(os.path.join(ROOT, "TABLES.md"), "w") as f:
        f.write("\n".join(parts) + "\n")
    with open(os.path.join(ROOT, "SHA256SUMS"), "w") as f:
        f.write("\n".join(checksums()) + "\n")
    print("wrote", os.path.join(ROOT, "TABLES.md"))


if __name__ == "__main__":
    main()
