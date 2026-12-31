module LruTest (tests) where

import Lru
import Test.HUnit

tests :: Test
tests =
  "lru" ~:
    [ lru 1 10 200 @?= 0xf352ff62
    , lru 9 10 200 @?= 0x8b90ff8e
    , lru 2026 10 200 @?= 0x72c6d165
    ]
