"""v0.25 economic security analysis (not consensus code).

``esi``     exact Economic Security Index arithmetic with explicit UNKNOWN values
``stats``   exact one-sided Clopper-Pearson bounds, Bonferroni, independence audit
``longterm`` integer long-horizon reserve and emission simulation
``concentration`` quorum overlap and seat-concentration analysis

Nothing in this package changes consensus state. The consensus side of v0.25
(exclusive reserve obligations) lives in ``omunta.core.reserve``.
"""
