# inquisitor_accounts_locked_accounts

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de comptes dont le champ mot de passe de `/etc/shadow` commence par `!` ou par `*`, c'est-à-dire dont le mot de passe est verrouillé. La valeur est comptée sans jugement : un hôte sain compte normalement beaucoup de comptes verrouillés, tous ses comptes de service. Une baisse de cette valeur mérite un regard, car elle veut dire qu'un compte verrouillé a reçu un secret. La série n'est pas émise quand `/etc/shadow` est illisible.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle, à corréler avec [`inquisitor_accounts_total`](inquisitor_accounts_total.md).

## Trouver la source

```bash
awk -F: '$2 ~ /^[!*]/' /etc/shadow
grep inquisitor_accounts_locked_accounts \
    /var/lib/prometheus/node-exporter/inquisitor_accounts.prom
```

La première commande liste les comptes verrouillés, et demande les droits de lecture sur `/etc/shadow`. La seconde donne la valeur du dernier run.

## Faux positif

Aucun faux positif connu.
