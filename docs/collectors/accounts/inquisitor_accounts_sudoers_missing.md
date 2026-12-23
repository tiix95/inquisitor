# inquisitor_accounts_sudoers_missing

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `sudo_groups` dans `[accounts]` |

## Ce qu'elle mesure

Nombre de comptes administratifs présents dans la baseline et absents des groupes de `sudo_groups` aujourd'hui. Un départ, un compte supprimé ou un groupe renommé produisent une valeur non nulle. La perte d'un administrateur n'est pas une élévation de privilèges, mais elle peut accompagner un verrouillage : couper l'accès des autres administrateurs fait partie du scénario de prise de contrôle.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep 'baseline administrators gone'
python3 -m json.tool /var/lib/inquisitor/baseline/accounts.json
```

La première commande nomme les comptes disparus. La seconde montre la liste d'administrateurs de référence.

## Faux positif

Tout retrait légitime d'administrateur reste compté jusqu'à la recapture de la baseline :

```bash
inquisitor baseline --collector accounts
```
