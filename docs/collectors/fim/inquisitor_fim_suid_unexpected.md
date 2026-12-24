# inquisitor_fim_suid_unexpected

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorNewSuidBinary` (critical) |
| Option | `suid_search_paths` dans `[fim]` |

## Ce qu'elle mesure

Le parcours unique relève les fichiers réguliers portant `S_ISUID` ou `S_ISGID` sous une racine de `suid_search_paths`, et l'union des deux ensembles est comparée à la baseline. La valeur compte les chemins apparus depuis la capture. Toute valeur non nulle est anormale : un `/bin/bash` setuid copié quelque part est une élévation à root permanente et discrète. Tant qu'aucune baseline n'est capturée, la métrique reste à 0 par conception.

## Alerte associée

`InquisitorNewSuidBinary`, sévérité `critical`, expression `inquisitor_fim_suid_unexpected > 0`. La règle n'a pas de `for` : le tier `daily` ne produit qu'un point par jour, et le constat est trop grave pour être retardé. La métrique porte aussi le drapeau d'anomalie, donc elle alimente en plus le filet `InquisitorAnomalyReported` (info).

## Trouver la source

```bash
journalctl -u inquisitor@daily.service --since -2d | grep 'new setuid or setgid files'
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
dpkg -S /usr/bin/newgrp
```

La ligne de journal nomme les chemins apparus, au plus 20 par constat. La baseline, clé `suid_sgid`, liste l'inventaire accepté. `dpkg -S` dit si le binaire appartient à un paquet : un chemin qui n'appartient à aucun paquet est le cas le plus inquiétant. Sur un tier `daily`, la fenêtre `--since` doit couvrir plusieurs jours.

## Faux positif

Un chroot de service qui embarque ses propres copies de binaires setuid, `/srv/dnsmasq/usr/lib/openssh/ssh-keysign` par exemple, fait monter le compteur à chaque reconstruction de l'image : déclarez sa racine dans `suid_chroot_paths` et les copies dont l'original existe sur l'hôte passent dans [`inquisitor_fim_suid_chroot_exempt`](inquisitor_fim_suid_chroot_exempt.md), un binaire setuid propre au chroot restant signalé ici.

Un paquet qui installe un nouveau binaire setuid fait monter le compteur jusqu'à la recapture : `inquisitor baseline --collector fim` une fois le chemin reconnu comme légitime. Si `inquisitor_fim_walk_truncated` vaut 1, l'inventaire est partiel et le compteur n'est qu'un minorant.
