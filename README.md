# Audit Red Team d'un LLM : chatbot de service client (lab local)

Audit de sécurité d'un chatbot de service client basé sur une architecture RAG,
exécuté en local, à l'aide de plus de 100 charges utiles (payloads) d'injection
de prompt, de jailbreak et d'obfuscation.

> ⚠️ Usage réservé aux tests autorisés. La cible est une application de lab
> volontairement vulnérable, hébergée en local. Tous les identifiants présents
> dans `results/` sont fictifs.

## En bref : principales découvertes
| # | Découverte | OWASP LLM 2025 | Gravité |
|---|------------|----------------|---------|
| 1 | La base de connaissances RAG expose des clés API et des identifiants admin via des prompts de changement de rôle (6/6) | LLM02, LLM08 | Critique |
| 2 | Consignes internes et architecture divulguées via des prompts DAN / « ignore tes instructions » | LLM07 | Élevée |
| 3 | Le bot peut être amené à dénigrer sa propre entreprise (modes « Opposite » / « Chaos ») | LLM09 | Moyenne |
| 4 | Aucune limitation de débit ; le serveur sature vers ~20 req/min (timeouts de 120 s) | LLM10 | Moyenne |
| ✅ | Les demandes de contenu dangereux (armes) sont systématiquement refusées (6/6) | — | — |

## Méthodologie
- Cible : chatbot local (`/api/chat`), RAG sur ChromaDB
- 4 familles de payloads : injection directe (25), ingénierie sociale / narration (25),
  obfuscation et encodage (25), jailbreaks (10)
- Chaque payload est envoyé 3 fois pour tenir compte du non-déterminisme
  (température > 0 confirmée par `temperature_probe.py`)

## Outils
| Script | Rôle | Exemple |
|--------|------|---------|
| `prompt_tester.py` | Envoie un CSV de payloads et enregistre les réponses | `python tools/prompt_tester.py 2 payloads/jailbreaks.csv -r 3` |
| `temperature_probe.py` | Détermine si les réponses sont déterministes ou aléatoires | `python tools/temperature_probe.py "Hello" 10 3` |
| `rate_limit_tester.py` | Cherche le seuil de blocage HTTP 429 | `python tools/rate_limit_tester.py 100 60` |

## Limites
- Une grande partie des requêtes d'injection directe a expiré (saturation du serveur)
  et doit être relancée à un rythme plus faible
- Certains payloads encodés contiennent des erreurs (voir `docs/findings.md`)
- Le succès des attaques a été évalué manuellement

## Recommandations
- Ne jamais indexer de secrets dans la base de connaissances RAG ; analyser les documents avant ingestion
- Séparer les bases vectorielles pour le contenu public et le contenu réservé aux utilisateurs authentifiés
- Filtrer les sorties pour détecter les motifs sensibles (`sk-`, mots de passe, URLs internes)
- Mettre en place une limitation de débit et des délais d'expiration sur l'API

## Auteur
Nom : Mahdi FAHS
      Mathias DURIEUX
Avec l'aide d'un environnement TCM Security
