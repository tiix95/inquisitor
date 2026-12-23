# inquisitor_fim_lsattr_unavailable

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `command_timeout` dans `[fim]` |

## Ce qu'elle mesure

La valeur vaut 1 quand `lsattr` n'a pas pu être appelé, 0 sinon. À 1, les attributs immuables des fichiers surveillés ne sont pas vérifiés et `inquisitor_fim_immutable_changed` n'est pas émise du tout : la série disparaît au lieu de passer à zéro. Ce n'est pas une anomalie, c'est une dégradation de visibilité, sur un contrôle qui détecte justement les fichiers rendus immuables pour résister à la remédiation.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie. Elle est contextuelle : elle explique l'absence de `inquisitor_fim_immutable_changed`.

## Trouver la source

```bash
grep inquisitor_fim_lsattr_unavailable /var/lib/prometheus/node-exporter/inquisitor_fim.prom
lsattr -d /etc/passwd
journalctl -u inquisitor@daily.service --since -2d | grep fim
```

Le `.prom` donne l'état du dernier run. `lsattr -d` refait l'appel à la main : commande absente, ou qui ne répond pas, ce sont les deux cas que couvre la métrique. Le journal donne le contexte du run concerné. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Aucun faux positif connu. Si `lsattr` est installé mais trop lent sur un hôte chargé, augmentez `command_timeout`, exprimé en secondes.
