# inquisitor_accounts_auth_accepted_recent

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `auth_window` et `auth_log` dans `[accounts]` |

## Ce qu'elle mesure

Nombre d'authentifications SSH acceptées sur la fenêtre glissante `auth_window`, dont la valeur est reprise dans le label `window`. Sont comptées les lignes du journal SSH contenant `accepted password`, `accepted publickey` ou `accepted keyboard`. Prise seule, la série est une mesure d'activité normale. Son intérêt est la corrélation : une acceptation isolée juste après une série d'échecs est le signal d'une intrusion réussie.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. La série est explicitement citée comme contexte de triage par `InquisitorBruteForce`, qui se déclenche sur [`inquisitor_accounts_auth_failures_recent`](inquisitor_accounts_auth_failures_recent.md).

## Trouver la source

```bash
journalctl -u ssh -u sshd --since -1h --no-pager -o cat | grep -i 'accepted '
who
```

La première commande nomme les comptes et les adresses des connexions acceptées. La seconde montre les sessions encore ouvertes qui en résultent.

## Faux positif

Aucun faux positif connu. Un pic d'acceptations pendant une fenêtre de maintenance est attendu ; c'est la corrélation avec cette fenêtre qui tranche.
