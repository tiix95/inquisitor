# inquisitor_accounts_ssh_authorized_keys

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | `user` |
| Anomalie | non |
| Alerte | aucune |
| Option | `per_user_key_counts`, `watch_users` et `system_uid_max` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de clés SSH autorisées détenues par un compte, une série par compte surveillé. Les fichiers lus sont `~/.ssh/authorized_keys` et `~/.ssh/authorized_keys2`, lignes de commentaire exclues. La série n'est émise que si `per_user_key_counts` vaut `true` : le label `user` est non borné, donc coûteux en cardinalité sur un hôte à nombreux comptes. Elle sert à savoir quel compte porte les clés, là où [`inquisitor_accounts_ssh_authorized_keys_total`](inquisitor_accounts_ssh_authorized_keys_total.md) ne donne que la somme.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle, destinée au triage d'un constat porté par [`inquisitor_accounts_ssh_authorized_keys_unexpected`](inquisitor_accounts_ssh_authorized_keys_unexpected.md).

## Trouver la source

```bash
grep inquisitor_accounts_ssh_authorized_keys \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
grep -c '^[^#]' /home/USER/.ssh/authorized_keys
```

La première commande montre la répartition par compte du dernier run. La seconde recompte les clés d'un compte donné, `USER` étant à remplacer.

## Faux positif

Aucun faux positif connu. Si la série est absente, c'est que `per_user_key_counts` vaut `false`, son défaut.
