module ParseTest (tests) where

import Parse
import Test.HUnit

tests :: Test
tests =
  "parse" ~:
    [ parse 1 50 2 @?= 0x918887bd
    , parse 9 50 2 @?= 0x2f8d9551
    , parse 2026 50 2 @?= 0x8cbe556f
    ]
