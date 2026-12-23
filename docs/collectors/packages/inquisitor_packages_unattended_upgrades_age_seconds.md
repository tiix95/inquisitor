# inquisitor_packages_unattended_upgrades_age_seconds

| | |
|---|---|
| Collecteur | [`packages`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `unattended_upgrades_dir` dans `[packages]` |

## Ce qu'elle mesure

Secondes écoulées depuis la dernière exécution d'unattended-upgrades, calculées à partir du mtime le plus récent des fichiers de `unattended_upgrades_dir`. La métrique n'est émise que si ce répertoire existe : sur un hôte qui n'utilise pas unattended-upgrades, la série est absente et c'est voulu. Là où le mécanisme est censé tourner, une valeur qui grandit indéfiniment dit que les correctifs ne s'installent plus tout seuls, alors que personne ne les installe à la main non plus.

## Alerte associée

Aucune règle dédiée, et pas de drapeau d'anomalie : la métrique est contextuelle. Si vous alertez dessus, utilisez `absent()` avec précaution : une série absente veut dire « pas d'unattended-upgrades ici », pas « exécution très ancienne ».

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep packages
ls -l /var/log/unattended-upgrades
```

Le journal du tier `daily` situe le run et signale un échec du collecteur ; la fenêtre `--since` doit couvrir plusieurs jours. La seconde commande montre les mtime dont l'agent retient le plus récent.

## Faux positif

Aucun faux positif connu. Si le répertoire de logs est ailleurs sur cet hôte, ajustez `unattended_upgrades_dir` dans `[packages]` plutôt que de conclure à une absence d'exécution.
