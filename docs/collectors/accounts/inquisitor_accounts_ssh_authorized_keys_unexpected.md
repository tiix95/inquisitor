# inquisitor_accounts_ssh_authorized_keys_unexpected

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorSshKeyAdded` (warning) |
| Option | `watch_users` et `system_uid_max` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de clés SSH autorisées absentes de la baseline. L'entrée comparée est le couple `compte:empreinte`, l'empreinte étant le SHA-256 du blob base64 de la clé : une même clé déplacée d'un compte à l'autre compte donc comme nouvelle. Ajouter une clé publique dans un `authorized_keys` est le mécanisme de persistance le plus courant sur un hôte Linux, et il ne laisse aucune trace dans la base des comptes.

## Alerte associée

`InquisitorSshKeyAdded`, sévérité `warning`.

```promql
inquisitor_accounts_ssh_authorized_keys_unexpected > 0
```

Aucun `for` : le tier `slow` tourne toutes les 5 minutes et la comparaison est stable d'un run à l'autre, donc il n'y a pas d'oscillation à filtrer.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h \
    | grep 'authorized keys not in baseline'
python3 -m json.tool /var/lib/inquisitor/baseline/accounts.json
```

La première commande donne les comptes concernés ; les clés elles-mêmes ne sont jamais journalisées. La seconde montre les empreintes de référence, à comparer compte par compte.

## Faux positif

Un déploiement par Ansible, un pipeline CI ou une rotation de clés fait apparaître des clés ici. Recapturez la baseline une fois l'opération terminée :

```bash
inquisitor baseline --collector accounts
```
