module Files (files) where

import Data.Text qualified as T
import Data.Text.Encoding (encodeUtf8)
import Data.Text.IO qualified as T
import Kit
import System.Directory (removeFile)

files :: Word32 -> Int -> IO Word32
files seed n = do
  T.writeFile path (T.unlines (evalState (replicateM n word) seed))
  text <- T.readFile path
  removeFile path
  pure (chain (map (fnv . encodeUtf8) (T.lines text)))
  where
    path = "chore.txt"
