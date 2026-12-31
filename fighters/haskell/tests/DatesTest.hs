module DatesTest (tests) where

import Dates
import Test.HUnit

tests :: Test
tests =
  "dates" ~:
    [ dates 1 20 @?= 0xcf77366d
    , dates 9 20 @?= 0x10e41e19
    , dates 2026 20 @?= 0x02a64521
    ]
