# inquisitor_accounts_missing

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'entrées `nom:UID:shell` présentes dans la baseline et absentes de la base des comptes actuelle. Une suppression de compte, un renommage et un changement d'UID ou de shell comptent tous ici, le dernier cas incrémentant en même temps [`inquisitor_accounts_unexpected`](inquisitor_accounts_unexpected.md). La disparition d'un compte est rarement une attaque, mais elle signale un hôte qui a changé sans que la baseline suive.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'baseline accounts gone'
python3 -m json.tool /var/lib/inquisitor/baseline/accounts.json
```

La première commande nomme les comptes disparus. La seconde montre l'état de référence auquel l'agent compare.

## Faux positif

Toute suppression légitime de compte reste comptée jusqu'à la recapture de la baseline :

```bash
inquisitor baseline --collector accounts
```
