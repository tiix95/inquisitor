# inquisitor_accounts_empty_password_accounts

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorEmptyPasswordAccount` (critical) |
| Option | aucune |

## Ce qu'elle mesure

Nombre de comptes dont le deuxième champ de `/etc/shadow`, celui du mot de passe, est vide. Un champ vide autorise une authentification sans aucun secret : selon la configuration PAM, le compte s'ouvre en tapant son nom. Les comptes concernés sont journalisés au niveau `warning`. La série n'est pas émise quand `/etc/shadow` est illisible, cas signalé par [`inquisitor_accounts_shadow_unreadable`](inquisitor_accounts_shadow_unreadable.md).

## Alerte associée

`InquisitorEmptyPasswordAccount`, sévérité `critical`.

```promql
inquisitor_accounts_empty_password_accounts > 0
```

Aucun `for` : un mot de passe vide est exploitable immédiatement, et il n'existe pas d'état transitoire légitime à amortir.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h \
    | grep 'accounts with an empty password'
awk -F: '$2 == ""' /etc/shadow
```

La première commande nomme les comptes constatés. La seconde refait la lecture de l'agent et demande les droits de lecture sur `/etc/shadow`.

## Faux positif

Aucun faux positif connu. Il n'y a pas d'option d'exemption : le compte doit recevoir un mot de passe ou être verrouillé.
