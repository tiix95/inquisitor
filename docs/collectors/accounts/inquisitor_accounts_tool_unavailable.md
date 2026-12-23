# inquisitor_accounts_tool_unavailable

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | `tool` (`getent`, `journalctl`, `who`) |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[accounts]` |

## Ce qu'elle mesure

Un point par outil externe dont dépend le collecteur. `tool="getent"` vaut 1 quand ni `getent passwd` ni le repli sur `/etc/passwd` n'ont produit un seul compte. `tool="journalctl"` vaut 1 quand la lecture du journal SSH a échoué, auquel cas les compteurs d'authentification proviennent du fichier `auth_log`. `tool="who"` vaut 1 quand `who` a échoué, et les deux métriques de sessions ne sont alors pas émises du tout. Une valeur à 1 dit que la mesure est aveugle sur cette partie de l'identité, pas que l'hôte est sain.

## Alerte associée

Aucune règle dédiée. La métrique ne porte pas le drapeau d'anomalie, donc le filet `InquisitorAnomalyReported` ne la couvre pas non plus. Elle est purement contextuelle : c'est une série à interroger pendant le triage, pour savoir si un zéro est une bonne nouvelle ou une cécité.

## Trouver la source

```bash
grep inquisitor_accounts_tool_unavailable \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
inquisitor --verbose show --collector accounts
```

La première commande montre lequel des trois outils est tombé. La seconde rejoue le collecteur en affichant les lignes informationnelles, qui nomment le repli employé.

## Faux positif

Aucun faux positif connu. Un outil réellement absent se corrige en installant son paquet ; une commande qui dépasse son délai se corrige en augmentant `command_timeout`, dont le défaut est de 20 secondes.
