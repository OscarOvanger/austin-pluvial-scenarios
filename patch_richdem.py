"""Apply the minimal, repeatable RichDEM outlet-key lifetime correction.

The pinned fork's OutletLink owns std::pair fields, but its reference aliases
continue to point at the source key when copied into unordered_map. Rehashing
then uses mutated/dangling references. Removing aliases and hashing owned pair
fields preserves the ordering and hash formula while restoring value semantics.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

PATCH_VERSION='outletlink-owned-values-v1'
HEADER='include/richdem/depressions/depression_hierarchy.hpp'
ORIGINAL_STRUCT='''struct OutletLink : std::pair<dh_label_t, dh_label_t> {
  dh_label_t& depa = std::pair<dh_label_t, dh_label_t>::first;
  dh_label_t& depb = std::pair<dh_label_t, dh_label_t>::second;
  OutletLink(dh_label_t a, dh_label_t b) :
    std::pair<dh_label_t, dh_label_t>((a<b)?a:b, (a<b)?b:a) {}
};'''
PATCHED_STRUCT='''struct OutletLink : std::pair<dh_label_t, dh_label_t> {
  // Travis outletlink-owned-values-v1: map keys must not alias a temporary key.
  OutletLink(dh_label_t a, dh_label_t b) :
    std::pair<dh_label_t, dh_label_t>((a<b)?a:b, (a<b)?b:a) {}
};'''
ORIGINAL_HASH='return out.depa ^ (out.depb + 0x9e3779b9 + (out.depa << 6) + (out.depa >> 2));'
PATCHED_HASH='return out.first ^ (out.second + 0x9e3779b9 + (out.first << 6) + (out.first >> 2));'


def patched_text(text):
    if text.count(PATCHED_STRUCT)==1 and text.count(PATCHED_HASH)==1:
        return text,False
    if text.count(ORIGINAL_STRUCT)!=1 or text.count(ORIGINAL_HASH)!=1:
        raise ValueError('RichDEM header differs from the pinned source or is partially patched; refusing an ambiguous edit.')
    return text.replace(ORIGINAL_STRUCT,PATCHED_STRUCT).replace(ORIGINAL_HASH,PATCHED_HASH),True


def apply(source):
    path=Path(source).resolve()/HEADER
    original=path.read_bytes()
    # Preserve the source's existing newline convention.
    newline='\r\n' if b'\r\n' in original else '\n'
    text=original.decode('utf-8').replace('\r\n','\n')
    updated,changed=patched_text(text)
    if changed:
        path.write_bytes(updated.replace('\n',newline).encode('utf-8'))
    return {'patch_version':PATCH_VERSION,'header':str(path),'changed':changed,
            'sha256_before':hashlib.sha256(original).hexdigest(),
            'sha256_after':hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1]/'.deps/richdem')
    args=parser.parse_args()
    print(json.dumps(apply(args.source),indent=2))


if __name__=='__main__':
    main()
