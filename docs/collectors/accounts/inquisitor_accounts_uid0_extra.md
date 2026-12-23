# inquisitor_accounts_uid0_extra

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorRootAccountAdded` (critical) |
| Option | aucune |

## Ce qu'elle mesure

Nombre de comptes d'UID 0 au-delà de root lui-même : le total des UID 0 moins un, jamais négatif. Toute valeur supérieure à zéro signifie qu'un second compte possède les pleins pouvoirs du noyau. Ajouter une ligne d'UID 0 dans `/etc/passwd` est la porte dérobée la moins coûteuse qui soit, et elle reste invisible dans la sortie de `id` pour le nom d'origine.

## Alerte associée

`InquisitorRootAccountAdded`, sévérité `critical`.

```promql
inquisitor_accounts_uid0_extra > 0
```

Aucun `for` : un second compte root n'apparaît jamais par accident, il n'y a rien à amortir et toute temporisation ne ferait que retarder le constat.

## Trouver la source

```bash
getent passwd | awk -F: '$3 == 0'
journalctl -u inquisitor@slow.service --since -1h | grep 'UID 0'
```

La première commande nomme les comptes concernés, root compris. La seconde donne la liste déjà journalisée par l'agent au moment du constat.

## Faux positif

Aucun faux positif connu. Un second compte d'UID 0 légitime n'existe pas : si l'un d'eux est voulu, c'est une décision à revoir, pas une alerte à calmer.
