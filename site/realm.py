#!/usr/bin/env python3
"""A realm for trying the site out on one machine: garden/hub's, with the site as a client and people whose password is their name.
usage: python3 site/realm.py CLIENT.json NAME... > garden-realm.json"""
import json, os, sys

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'garden', 'hub', 'realm.json')) as f:
    realm = json.load(f)
with open(sys.argv[1]) as f:
    realm['clients'].append(json.load(f))
realm['users'] = [{'username': n, 'enabled': True, 'email': n + '@example.com', 'emailVerified': True, 'firstName': n.title(), 'lastName': 'Example', 'attributes': {'team': ['home']},
                   'credentials': [{'type': 'password', 'value': n, 'temporary': False}], 'realmRoles': ['default-roles-garden']} for n in sys.argv[2:]]
json.dump(realm, sys.stdout, indent=1)
