# inquisitor_accounts_ssh_authorized_keys_total

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `watch_users` et `system_uid_max` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de clés SSH autorisées, tous comptes surveillés confondus. Les comptes surveillés sont ceux de `watch_users` ; si l'option est vide, c'est root plus tout compte d'UID supérieur ou égal à `system_uid_max` possédant un répertoire personnel existant. Aucune clé publique n'atteint la métrique : seul le blob base64 est haché. La valeur mesure le nombre de portes d'entrée SSH ouvertes sur l'hôte ; son évolution compte plus que sa valeur absolue.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série contextuelle ; c'est la comparaison à la baseline, dans [`inquisitor_accounts_ssh_authorized_keys_unexpected`](inquisitor_accounts_ssh_authorized_keys_unexpected.md), qui porte le constat.

## Trouver la source

```bash
grep inquisitor_accounts_ssh_authorized_keys_total \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
inquisitor --verbose show --collector accounts
```

La première commande donne la valeur du dernier run. La seconde relit les `authorized_keys` maintenant, sans écrire de fichier `.prom` ni toucher à la baseline.

## Faux positif

Aucun faux positif connu. Un total à zéro inattendu vient presque toujours d'un `watch_users` trop restrictif, ou de comptes sans répertoire personnel existant.
