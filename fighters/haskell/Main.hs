module Main (main) where

import Base64
import Bigint
import Csv
import Data.Foldable (for_)
import Data.Word (Word32)
import Dates
import Digest
import Files
import Json
import Life
import Lru
import Markdown
import Matrix
import Mix
import Nbody
import Parse
import Regex
import Route
import Shapes
import Sieve
import Snapshots
import Sort
import Squeeze
import System.IO
import Text.Printf (printf)
import Trees
import Vm
import Words

answer :: String -> Word32 -> [Int] -> IO Word32
answer job seed sizes = case (job, sizes) of
  ("files", [n]) -> files seed n
  ("base64", [n]) -> pure (base64 seed n)
  ("bigint", [n, rounds]) -> pure (bigint seed n rounds)
  ("csv", [n]) -> pure (csv seed n)
  ("dates", [n]) -> pure (dates seed n)
  ("digest", [n, rounds]) -> pure (digest seed n rounds)
  ("json", [n]) -> pure (json seed n)
  ("life", [size, rounds]) -> pure (life seed size rounds)
  ("lru", [room, steps]) -> pure (lru seed room steps)
  ("markdown", [blocks]) -> pure (markdown seed blocks)
  ("matrix", [n]) -> pure (matrix seed n)
  ("mix", [steps]) -> pure (mix seed steps)
  ("nbody", [steps]) -> pure (nbody seed steps)
  ("parse", [terms, rounds]) -> pure (parse seed terms rounds)
  ("regex", [n]) -> pure (regex seed n)
  ("route", [n]) -> pure (route seed n)
  ("shapes", [steps]) -> pure (shapes seed steps)
  ("sieve", [n]) -> pure (sieve seed n)
  ("snapshots", [n]) -> pure (snapshots seed n)
  ("sort", [n]) -> pure (sort seed n)
  ("squeeze", [n]) -> pure (squeeze seed n)
  ("trees", [depth, rounds]) -> pure (trees seed depth rounds)
  ("vm", [loops]) -> pure (vm seed loops)
  ("words", [n]) -> pure (wordCount seed n)
  _ -> fail ("no such question: " ++ job)

main :: IO ()
main = do
  hSetBuffering stdout LineBuffering
  questions <- getContents
  for_ (map words (lines questions)) \case
    job : seed : sizes -> answer job (read seed) (map read sizes) >>= printf "%08x\n"
    _ -> fail "a question is a job, a seed and its sizes"
