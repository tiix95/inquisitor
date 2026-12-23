# inquisitor_accounts_ssh_authorized_keys_missing

| | |
|---|---|
| Collecteur | [`accounts`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `watch_users` et `system_uid_max` dans `[accounts]` |

## Ce qu'elle mesure

Nombre d'entrées `compte:empreinte` présentes dans la baseline et absentes des `authorized_keys` actuels. Une clé retirée, un fichier `authorized_keys` effacé et un répertoire personnel devenu inaccessible produisent tous une valeur non nulle. Ce n'est pas un signal d'intrusion, mais une perte d'accès : un effacement en masse peut aussi être un nettoyage de traces.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : le filet `InquisitorAnomalyReported` ne la couvre pas. Série purement contextuelle.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h \
    | grep 'baseline authorized keys gone'
python3 -m json.tool /var/lib/inquisitor/baseline/accounts.json
```

La première commande donne les comptes dont une clé a disparu. La seconde montre les empreintes de référence encore attendues.

## Faux positif

Toute révocation de clé légitime reste comptée jusqu'à la recapture de la baseline :

```bash
inquisitor baseline --collector accounts
```
