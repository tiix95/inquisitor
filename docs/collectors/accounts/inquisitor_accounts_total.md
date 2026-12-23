# inquisitor_accounts_total

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de comptes présents dans la base des comptes de l'hôte. La base est lue par `getent passwd`, ce qui inclut les comptes LDAP et SSSD, avec un repli sur `/etc/passwd`. Une ligne n'est comptée que si elle possède au moins sept champs et un UID et un GID numériques. La valeur n'est jamais anormale en soi : elle sert de dénominateur aux autres séries et montre une création ou une suppression massive de comptes.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle. La dérive compte par compte est portée par [`inquisitor_accounts_unexpected`](inquisitor_accounts_unexpected.md) et [`inquisitor_accounts_missing`](inquisitor_accounts_missing.md).

## Trouver la source

```bash
getent passwd | wc -l
grep inquisitor_accounts_total \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande refait exactement la lecture de l'agent. La seconde donne la valeur du dernier run, à comparer avec la précédente.

## Faux positif

Aucun faux positif connu.
