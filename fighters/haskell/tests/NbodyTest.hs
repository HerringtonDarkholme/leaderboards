module NbodyTest (tests) where

import Nbody
import Test.HUnit

tests :: Test
tests =
  "nbody" ~:
    [ nbody 1 10 @?= 0x00347cb1
    , nbody 9 10 @?= 0x0034cda5
    , nbody 2026 10 @?= 0x0037d10c
    ]
