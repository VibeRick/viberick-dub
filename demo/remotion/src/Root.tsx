import { Composition, Folder } from "remotion";
import { Film, filmFrames, SCENES } from "./film/Film";
import { Intro, introFrames } from "./intro/Intro";
import { IntroPage, introPageFrames } from "./intro/IntroPage";
import { IntroFilm, introFilmFrames } from "./intro/IntroFilm";
import { Film8, film8Frames, SCENES8 } from "./film8/Scenes";
import { Film9, film9Frames, SCENES9 } from "./film9/Film9";

// The submission film, plus one composition per scene for quick previews.
export const RemotionRoot = () => (
  <>
    <Composition id="VibeRickDubFilm" component={Film} width={1920} height={1080} fps={30} durationInFrames={filmFrames} defaultProps={{}} />
    <Composition id="Intro125" component={Intro} width={1920} height={1080} fps={30} durationInFrames={introFrames} defaultProps={{}} />
    <Composition id="IntroPage" component={IntroPage} width={1920} height={1080} fps={30} durationInFrames={introPageFrames} defaultProps={{}} />
    <Composition id="IntroFilm" component={IntroFilm} width={1920} height={1080} fps={30} durationInFrames={introFilmFrames} defaultProps={{}} />
    <Composition id="Film8" component={Film8} width={1920} height={1080} fps={30} durationInFrames={film8Frames} defaultProps={{}} />
    <Composition id="Film9" component={Film9} width={1920} height={1080} fps={30} durationInFrames={film9Frames} defaultProps={{}} />
    <Folder name="Film9Scenes">
      {SCENES9.map(s => <Composition key={s.id} id={`F9-${s.id}`} component={s.C} width={1920} height={1080} fps={30} durationInFrames={s.frames} defaultProps={{}} />)}
    </Folder>
    <Folder name="Film8Scenes">
      {SCENES8.map(s => <Composition key={s.id} id={`F8-${s.id}`} component={s.C} width={1920} height={1080} fps={30} durationInFrames={s.frames} defaultProps={{}} />)}
    </Folder>
    <Folder name="FilmScenes">
      {SCENES.map(s => <Composition key={s.id} id={`Film-${s.id}`} component={Film} width={1920} height={1080} fps={30} durationInFrames={s.frames} defaultProps={{ only: s.id }} />)}
    </Folder>
  </>
);
