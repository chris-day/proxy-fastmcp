# Proxy release notes v1.2.0

Implemented the proxy portion of the MDR diagram capability release. The consumer proxy now forwards all 14 released MDR read tools under `mdr_`, exposes three composed diagram tools, supports native persistent MDR IDs, optional logical Ecore resource identities, reviewed release-aware mappings, combined coverage and direct cross-source trace steps. The original Ecore five remain available. Administrative reindex remains unavailable through the consumer proxy.

Validation: 63 proxy tests, 80 MDR tests, 17 Ecore passes with one upstream skip, prior live federation smoke, new live v1.2 integration, and Zensical build. The HTTPS listener was stopped and not restarted. Live ChatGPT connector verification remains required. No live approved cross-source mappings or Ecore resource map were provided, so semantic links remain unasserted.
