# inquisitor_fim_files_unreadable

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `watch_paths` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les fichiers surveillés qui existent mais dont le hachage a échoué. L'entrée est alors enregistrée dans la baseline avec le marqueur `unreadable`, ce qui la garde stable au lieu de faire croire à une disparition. Ce n'est pas une anomalie mais une perte de visibilité : tant que la valeur est non nulle, le contrôle d'intégrité ne couvre pas ces fichiers. En pratique, c'est un agent qui tourne sans les privilèges nécessaires.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie. Elle est contextuelle : elle explique pourquoi `inquisitor_fim_files_watched` et les compteurs de divergence ne portent pas sur tout.

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'cannot hash watched file'
grep inquisitor_fim_files_unreadable /var/lib/prometheus/node-exporter/inquisitor_fim.prom
systemctl show inquisitor@daily.service -p CapabilityBoundingSet
```

La ligne de journal nomme chaque fichier non haché. Le `.prom` donne le compte du dernier run. Les capacités de l'unité disent si l'agent a de quoi lire `/etc/shadow`. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Un fichier réservé à root et un agent non privilégié produisent un compte permanent. Rendez le run privilégié, ou retirez de `watch_paths` ce qui restera illisible. Après correction, recapturez avec `inquisitor baseline --collector fim` : sinon les entrées passent du marqueur `unreadable` à une vraie empreinte et comptent comme modifiées.
