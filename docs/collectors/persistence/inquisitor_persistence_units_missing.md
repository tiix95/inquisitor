# inquisitor_persistence_units_missing

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | aucune |

## Ce qu'elle mesure

Le nombre d'unités systemd qui étaient activées au moment de la capture de la
baseline et qui ne le sont plus. La série n'est émise qu'une fois la baseline
capturée. Elle n'est pas marquée comme anomalie : désactiver une unité est
une opération d'administration banale. Elle reste utile en enquête, parce
qu'un service de sécurité désactivé — un agent de journalisation, un pare-feu
— apparaît ici et nulle part ailleurs dans ce collecteur.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle n'alimente pas non plus le filet
`InquisitorAnomalyReported`. Elle est purement contextuelle et se lit à la
main, ou en PromQL, pendant le triage d'un autre constat.

## Trouver la source

```bash
systemctl list-unit-files --state=enabled --no-legend --no-pager --plain
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
systemctl status <unite>
```

La première commande donne l'état courant, la baseline (clé `units_enabled`)
donne l'état de référence : les unités présentes dans la seconde et absentes
de la première sont celles que compte la métrique. `systemctl status` dit
ensuite si l'unité a été désactivée ou si le paquet a été désinstallé.

## Faux positif

Aucun faux positif connu. Une désactivation volontaire reste comptée jusqu'à
la recapture de la baseline : `inquisitor baseline --collector persistence`.
