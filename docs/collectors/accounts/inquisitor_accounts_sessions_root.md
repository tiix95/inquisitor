# inquisitor_accounts_sessions_root

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de sessions interactives ouvertes en root au moment du run : les lignes de `who` dont le premier champ vaut `root`. Sur un parc où l'on se connecte avec son compte nominatif avant de passer root par `sudo`, toute valeur non nulle mérite une explication. La série n'est pas émise du tout si `who` a échoué.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle, à corréler avec [`inquisitor_accounts_auth_accepted_recent`](inquisitor_accounts_auth_accepted_recent.md) pour savoir d'où vient la session.

## Trouver la source

```bash
who | grep '^root'
journalctl -u ssh -u sshd --since -1h --no-pager -o cat | grep -i 'accepted '
```

La première commande montre le terminal et l'adresse d'origine de chaque session root. La seconde dit par quel moyen l'authentification a été acceptée.

## Faux positif

Aucun faux positif connu. Une console locale ouverte en root compte comme une session distante : `who` ne les distingue pas dans cette métrique.
