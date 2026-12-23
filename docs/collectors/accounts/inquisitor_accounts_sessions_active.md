# inquisitor_accounts_sessions_active

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de sessions interactives ouvertes au moment du run, une ligne de `who` valant une session. La valeur est une photo instantanée prise toutes les 5 minutes : une session courte peut passer entre deux runs. Elle sert au triage, pour répondre à « quelqu'un était-il connecté quand le changement est arrivé ». La série n'est pas émise du tout si `who` a échoué, cas signalé par [`inquisitor_accounts_tool_unavailable`](inquisitor_accounts_tool_unavailable.md).

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle.

## Trouver la source

```bash
who
grep inquisitor_accounts_sessions_active \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande est la lecture de l'agent : elle nomme les comptes, les terminaux et les adresses d'origine. La seconde donne la valeur du dernier run.

## Faux positif

Aucun faux positif connu.
