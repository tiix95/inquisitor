# inquisitor_fim_suid_chroot_exempt

| | |
|---|---|
| Collecteur | [`fim`](README.md), tier `daily` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `suid_chroot_paths` dans `[fim]` |

## Ce qu'elle mesure

La valeur compte les fichiers réguliers setuid ou setgid rencontrés par le parcours unique sous une racine déclarée dans `suid_chroot_paths`, et exemptés parce qu'ils sont la copie d'un binaire de l'hôte. Ils sont comptés ici au lieu d'entrer dans l'inventaire `suid_sgid` de la baseline, donc ils ne font monter ni `inquisitor_fim_suid_total`, ni `inquisitor_fim_sgid_total`, ni `inquisitor_fim_suid_unexpected`.

L'exemption se décide chemin par chemin : le préfixe du chroot est retiré, et le chemin restant est cherché sur l'hôte. La copie n'est acceptée que si l'original existe, est un fichier régulier, et porte déjà les mêmes bits spéciaux, setuid pour setuid et setgid pour setgid. Ainsi `/srv/dnsmasq/usr/lib/openssh/ssh-keysign` est exempté parce que `/usr/lib/openssh/ssh-keysign` existe sur l'hôte et est setuid. Un fichier setuid qui n'existe nulle part ailleurs reste signalé dans `inquisitor_fim_suid_unexpected` : c'est ce qui empêche un attaquant de blanchir un binaire en le déposant dans un chroot déclaré. Une racine déclarée comme `/` est refusée, sinon chaque fichier setuid de l'hôte serait son propre original et le contrôle disparaîtrait.

L'option est vide par défaut, donc la métrique vaut 0 sur un hôte qui n'a déclaré aucun chroot.

## Alerte associée

Aucune règle ne cible cette métrique et elle ne porte pas le drapeau d'anomalie : elle est purement contextuelle. Une valeur stable est normale, l'image du chroot ne bougeant pas. Une hausse signifie qu'un binaire setuid de plus a été copié dans le chroot : vérifiez-le et comparez avec le paquet qui fournit le chroot.

```bash
find /srv/dnsmasq -perm /6000 -type f
```

Déclarez la racine la plus étroite possible. Si le chroot peut être monté `nosuid`, c'est encore mieux : l'exemption n'est qu'un aveu que ces binaires sont attendus.

## Trouver la source

```bash
grep inquisitor_fim_suid_chroot_exempt \
    /var/lib/prometheus/node-exporter/inquisitor_fim.prom
inquisitor --verbose show --collector fim
python3 -m json.tool /var/lib/inquisitor/baseline/fim.json
```

Le `.prom` donne la valeur du dernier run. `show` rejoue le collecteur sans écrire de `.prom` ni toucher la baseline. La baseline, clé `suid_sgid`, ne contient aucun des chemins exemptés : c'est la contrepartie du compteur. Les fichiers exemptés ne sont pas journalisés, donc le journal du tier `daily` ne les montre pas.

## Faux positif

La métrique n'en produit pas elle-même, elle en supprime. Au premier run après l'ajout de l'option, les chemins du chroot déjà présents dans la baseline sortent de l'inventaire et font monter `inquisitor_fim_suid_missing` une fois, jusqu'à la recapture par `inquisitor baseline --collector fim`. `suid_missing` ne porte pas le drapeau d'anomalie, donc cela ne déclenche aucune alerte.
